"""Scrivania di revisione: bozze versionate e simulazione senza mutare lo storico."""
import json
import hashlib
from datetime import date, timedelta
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, StrictBool, model_validator, field_validator

from .router import Account, require_role
from .store import audit, portal_db, query, transaction, uid, json_value, clob_value

router=APIRouter(prefix='/api/portal/reviews',tags=['Revisione atti'])


class Proposal(BaseModel):
    title: str = Field(min_length=5,max_length=200)
    structure: str = Field(min_length=1,max_length=100)
    principle_id: int = Field(gt=0)
    indication: str = Field(min_length=1,max_length=100)
    starts: date
    ends: date | None = None
    operation: Literal['add','close']
    source_act_id: int = Field(gt=0)
    target_authorization_id: int | None = Field(default=None,gt=0)
    rationale: str = Field(min_length=20,max_length=2000)

    @field_validator('title','rationale')
    @classmethod
    def meaningful(cls,value,info):
        value=value.strip()
        if len(value)<(20 if info.field_name=='rationale' else 5):
            raise ValueError('Testo significativo richiesto')
        return value

    @model_validator(mode='after')
    def dates(self):
        if len(self.rationale.strip())<20:
            raise ValueError('Motivazione di almeno 20 caratteri')
        if self.ends and self.ends<self.starts:
            raise ValueError('Intervallo non valido')
        if self.operation=='close' and (self.target_authorization_id is None or self.ends is not None):
            raise ValueError('Per chiudere indica ID autorizzazione e data di efficacia della chiusura, senza data fine')
        if self.operation=='add' and self.target_authorization_id is not None:
            raise ValueError('La nuova autorizzazione non deve indicare un ID da chiudere')
        return self


@router.get('')
def reviews(account: Account):
    require_role(account,'admin','reviewer')
    return portal_db.query('SELECT id,title,state,version,author_id,approved_by,created_at FROM hp_review ORDER BY created_at DESC FETCH FIRST 100 ROWS ONLY')


@router.post('',status_code=201)
def create_review(body: Proposal,account: Account):
    require_role(account,'admin','reviewer')
    item_id=uid()
    with transaction() as cursor:
        cursor.execute('INSERT INTO hp_review(id,author_id,title,proposal) VALUES(:id,:author,:title,:proposal)',
                       dict(id=item_id,author=account['id'],title=body.title,proposal=body.model_dump_json()))
        audit(cursor,account['id'],'review.create',item_id)
    return {'id':item_id,'state':'draft'}


def get_review(cursor,item_id,account,lock=False):
    require_role(account,'admin','reviewer')
    rows=query(cursor,'SELECT * FROM hp_review WHERE id=:id'+(' FOR UPDATE' if lock else ''),{'id':item_id})
    if not rows:
        raise HTTPException(404,'Bozza non trovata')
    return rows[0]


@router.get('/{item_id}')
def review_detail(item_id: str,account: Account):
    with transaction() as cursor:
        item=get_review(cursor,item_id,account)
        from .evidence import evidence_summary
        proposal=Proposal.model_validate(json_value(item['proposal']))
        references=query(cursor,"""SELECT s.denominazione structure_label,p.nome principle_label,
            DBMS_LOB.SUBSTR(i.descrizione,1000,1) indication_label FROM health.struttura s
            JOIN health.principio_attivo p ON p.id=:principle JOIN health.indicazione i ON i.codice=:indication AND i.principio_id=p.id
            WHERE s.codice=:structure""",dict(structure=proposal.structure,principle=proposal.principle_id,indication=proposal.indication))
        item['references']=references[0] if references else {}
        item['references_valid']=bool(references)
        item['evidence']=evidence_summary(cursor,item)
        item['attestation']=query(cursor,'SELECT * FROM hp_review_attestation WHERE review_id=:id',{'id':item_id})
        item['evidence_history']=query(cursor,'SELECT review_version,field_name,snapshot,actor_id,created_at FROM hp_review_evidence_history WHERE review_id=:id ORDER BY review_version DESC FETCH FIRST 100 ROWS ONLY',{'id':item_id})
        return item


class ProposalEdit(BaseModel):
    version: int = Field(ge=1)
    proposal: Proposal


@router.put('/{item_id}/proposal')
def edit_proposal(item_id: str, body: ProposalEdit, account: Account):
    from .evidence import canonical, proposal_hash
    with transaction() as cursor:
        item=get_review(cursor,item_id,account,True)
        if item['state']!='draft' or item['author_id']!=account['id']:
            raise HTTPException(403,'Solo l’autore può correggere una bozza non inviata')
        if item['version']!=body.version:
            raise HTTPException(409,'La bozza è cambiata. Ricarica prima di correggerla.')
        previous=query(cursor,'SELECT * FROM hp_review_evidence WHERE review_id=:id',{'id':item_id})
        snapshot=canonical({'previous_proposal':json_value(item['proposal']),'proposal':body.proposal.model_dump(mode='json'),'invalidated_evidence':previous})
        cursor.execute('DELETE FROM hp_review_evidence WHERE review_id=:id',{'id':item_id})
        cursor.execute('UPDATE hp_review SET proposal=:proposal,title=:title,version=version+1 WHERE id=:id',
                       dict(proposal=body.proposal.model_dump_json(),title=body.proposal.title,id=item_id))
        cursor.execute("""INSERT INTO hp_review_evidence_history(id,review_id,review_version,field_name,snapshot,actor_id)
            VALUES(:event,:review,:version,'_proposal',:snapshot,:actor)""",
            dict(event=uid(),review=item_id,version=body.version+1,snapshot=clob_value(cursor,snapshot),actor=account['id']))
        audit(cursor,account['id'],'review.proposal.edit',item_id,canonical({'version':body.version+1,'proposal_sha256':proposal_hash(body.proposal),'invalidated_fields':len(previous)}))
    return {'version':body.version+1,'state':'draft','evidence_invalidated':len(previous)}


def authorization_delta(proposal,authorizations,plans_by_day):
    """Intervalli inclusivi; la chiusura è efficace da starts, quindi termina il giorno prima."""
    def day(value):return value.date() if hasattr(value,'hour') else value
    before=[dict(id=a['id'],starts=day(a['data_inizio']),ends=day(a['data_fine']) if a['data_fine'] else None) for a in authorizations]
    after=[dict(a) for a in before]
    conflicts=[]
    if proposal.operation=='add':
        if any((a['ends'] is None or a['ends']>=proposal.starts) and (proposal.ends is None or a['starts']<=proposal.ends) for a in before):
            conflicts.append('Il nuovo intervallo si sovrappone a un’autorizzazione esistente.')
        after.append(dict(id=None,starts=proposal.starts,ends=proposal.ends))
    else:
        target=next((a for a in after if a['id']==proposal.target_authorization_id),None)
        if not target:
            conflicts.append('L’ID da chiudere non appartiene a struttura, principio e indicazione proposti.')
        elif target['starts']>=proposal.starts:
            conflicts.append('La chiusura non può precedere o coincidere con l’inizio dell’autorizzazione.')
        elif target['ends'] is not None and target['ends']<proposal.starts:
            conflicts.append('L’autorizzazione è già terminata prima della data proposta.')
        else:
            target['ends']=proposal.starts-timedelta(days=1)
    def active(intervals,when):return any(a['starts']<=when and (a['ends'] is None or when<=a['ends']) for a in intervals)
    counts={'total_plans':0,'authorized_before':0,'authorized_after':0,'newly_authorized':0,'newly_unauthorized':0}
    for record in plans_by_day:
        when=day(record['data_emissione']);n=record['total'];old=active(before,when);new=active(after,when)
        counts['total_plans']+=n;counts['authorized_before']+=int(old)*n;counts['authorized_after']+=int(new)*n
        counts['newly_authorized']+=int(not old and new)*n;counts['newly_unauthorized']+=int(old and not new)*n
    counts['plans_changed']=counts['newly_authorized']+counts['newly_unauthorized']
    return {'before':before,'after':after,'impact':counts,'conflicts':conflicts}


@router.post('/{item_id}/simulate')
def simulate(item_id: str,account: Account):
    with transaction() as cursor:
        item=get_review(cursor,item_id,account)
        proposal=Proposal.model_validate(json_value(item['proposal']))
        binds=dict(structure=proposal.structure,principle=proposal.principle_id,indication=proposal.indication)
        # Il principio attivo si ricava dall'indicazione: autorizzazione e piano non lo ripetono.
        existing=query(cursor,'''SELECT a.id,a.data_inizio,a.data_fine,a.atto_id FROM health.hp_effective_authorization a
            JOIN health.indicazione i ON i.codice=a.indicazione_codice
            WHERE a.struttura_codice=:structure AND i.principio_id=:principle AND a.indicazione_codice=:indication ORDER BY a.data_inizio''',binds)
        plans=query(cursor,'''SELECT p.data_emissione,COUNT(*) total FROM health.piano p
            JOIN health.indicazione i ON i.codice=p.indicazione_codice
            WHERE p.struttura_codice=:structure AND i.principio_id=:principle AND p.indicazione_codice=:indication GROUP BY p.data_emissione''',binds)
        valid=query(cursor,'''SELECT COUNT(*) n FROM health.indicazione i JOIN health.struttura s ON s.codice=:structure
            WHERE i.codice=:indication AND i.principio_id=:principle''',binds)[0]['n']
        act_exists=query(cursor,'SELECT COUNT(*) n FROM health.atto WHERE id=:id',{'id':proposal.source_act_id})[0]['n']
        linked=query(cursor,'''SELECT COUNT(*) n FROM health.atto t WHERE t.id=:act AND (
          EXISTS(SELECT 1 FROM health.autorizzazione a JOIN health.indicazione i ON i.codice=a.indicazione_codice
             WHERE a.atto_id=t.id AND i.principio_id=:principle)
          OR EXISTS(SELECT 1 FROM health.determina_farmaco df LEFT JOIN health.indicazione i ON i.codice=df.indicazione_codice
             WHERE df.determina_id=t.determina_id AND COALESCE(df.principio_id,i.principio_id)=:principle))''',dict(act=proposal.source_act_id,principle=proposal.principle_id))[0]['n']
        delta=authorization_delta(proposal,existing,plans)
        digest=hashlib.sha256(proposal.model_dump_json().encode()).hexdigest()
        audit(cursor,account['id'],'review.simulate',item_id,json.dumps({'version':item['version'],'sha256':digest,'changed':delta['impact']['plans_changed'],'conflicts':len(delta['conflicts'])}))
    return {'operation':proposal.operation,'version':item['version'],'proposal_sha256':digest,
            'existing_authorizations':existing,'plans_to_review':delta['impact']['plans_changed'],
            'references_exist':bool(valid and act_exists),'source_act_exists':bool(act_exists),
            'source_principle_structured_link':bool(linked),'source_semantically_verified':False,
            **delta,'changes_applied':False,
            'scope':'Confronto delle autorizzazioni alla data di emissione dei piani sintetici. Il collegamento strutturato non verifica il contenuto del PDF; erogazioni e valutazione clinica richiedono controlli separati.'}


class Decision(BaseModel):
    version: int = Field(ge=1)
    state: Literal['submitted','approved','rejected']
    confirm_source_review: StrictBool = False
    rationale: str = Field(default='', max_length=1000)

    @model_validator(mode='after')
    def explicit_review(self):
        self.rationale=self.rationale.strip()
        if self.state in ('approved','rejected') and len(self.rationale)<20:
            raise ValueError('Motiva la decisione con almeno 20 caratteri')
        if self.state=='approved' and not self.confirm_source_review:
            raise ValueError('Conferma di avere confrontato campi, citazioni e pagine originali')
        return self


@router.patch('/{item_id}')
def decide(item_id: str,body: Decision,account: Account):
    with transaction() as cursor:
        item=get_review(cursor,item_id,account,True)
        if item['version']!=body.version:
            raise HTTPException(409,'La bozza è stata modificata. Ricarica prima di continuare.')
        allowed={'draft':{'submitted'},'submitted':{'approved','rejected'},'approved':set(),'rejected':set()}
        if body.state not in allowed[item['state']]:
            raise HTTPException(409,'Transizione non consentita')
        if body.state in ('approved','rejected') and item['author_id']==account['id']:
            raise HTTPException(403,'Serve un secondo revisore per la decisione')
        from .evidence import require_complete, evidence_summary, canonical, proposal_hash
        proposal=Proposal.model_validate(json_value(item['proposal']))
        if body.state=='submitted' and item['author_id']!=account['id']:
            raise HTTPException(403,'Solo l’autore può inviare la propria bozza')
        if body.state in ('submitted','approved'):
            evidence,source_digest=require_complete(cursor,item,proposal)
        else:
            evidence=evidence_summary(cursor,item)
        version=body.version+1
        if body.state=='approved':
            cursor.execute('''INSERT INTO hp_review_attestation(review_id,proposal_sha256,evidence_sha256,source_sha256,reviewer_id,decision,rationale,reviewed_version,proposal_snapshot)
                VALUES(:id,:proposal,:evidence,:source,:actor,'approved',:rationale,:version,:snapshot)''',
                dict(id=item_id,proposal=evidence['proposal_sha256'],evidence=evidence['evidence_sha256'],source=source_digest,
                     actor=account['id'],rationale=clob_value(cursor,body.rationale),version=body.version,snapshot=clob_value(cursor,canonical(proposal.model_dump(mode='json')))))
        cursor.execute('UPDATE hp_review SET state=:state,version=:version,approved_by=:actor WHERE id=:id',
                       dict(state=body.state,version=version,actor=account['id'] if body.state=='approved' else None,id=item_id))
        snapshot=canonical({'state':body.state,'rationale':body.rationale,'proposal_sha256':proposal_hash(proposal),
                            'evidence_sha256':evidence['evidence_sha256'],'confirm_source_review':body.confirm_source_review})
        cursor.execute('''INSERT INTO hp_review_evidence_history(id,review_id,review_version,field_name,snapshot,actor_id)
            VALUES(:event,:review,:version,'_decision',:snapshot,:actor)''',
            dict(event=uid(),review=item_id,version=version,snapshot=clob_value(cursor,snapshot),actor=account['id']))
        audit(cursor,account['id'],'review.'+body.state,item_id,canonical({'version':version,'proposal_sha256':proposal_hash(proposal),'previous_state':item['state']}))
    return {'status':body.state,'version':body.version+1,'authorizations_changed':False}
