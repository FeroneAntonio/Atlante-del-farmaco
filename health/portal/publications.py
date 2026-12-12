"""Versioned regulatory overlay: writes only through the Oracle definer-rights package."""
import json
from typing import Literal

import oracledb
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StrictBool, model_validator

from health.config import Settings
from health.db import Database
from .router import Account, require_role
from .security import limiter
from .store import clob_value, json_value, portal_db, query, transaction

router=APIRouter(tags=['Pubblicazioni e avvisi'])
public_db=Database(Settings.from_env())


class AlertFilter(BaseModel):
    model_config=ConfigDict(extra='forbid')
    filter_version: Literal[1]=1
    structure: str | None=Field(default=None,min_length=1,max_length=100)
    principle_id: int | None=Field(default=None,gt=0)

    @model_validator(mode='after')
    def selected(self):
        if self.structure is None and self.principle_id is None:raise ValueError('Scegli una struttura o un principio')
        return self


def db_failure(error):
    code=error.args[0].code
    status={20101:403,20102:409,20103:409,20104:409,20105:422,20106:409,1403:404}.get(code,503)
    messages={20101:'Serve un secondo revisore abilitato con MFA attiva.',20102:'Versione o stato non più validi. Ricarica.',
      20103:'Proposta, riscontri o fonte non coincidono con l’attestazione approvata.',
      20104:'Conflitto negli intervalli o nelle dipendenze. Simula di nuovo prima di procedere.',
      20105:'Riferimenti, date o motivazione non validi.',20106:'Operazione non disponibile sullo stato corrente.',1403:'Elemento non trovato o non più attivo.'}
    raise HTTPException(status,messages.get(code,'Pubblicazione momentaneamente non disponibile. Nessuna modifica confermata.')) from None


class Publish(BaseModel):
    model_config=ConfigDict(extra='forbid')
    version: int=Field(ge=1)
    confirmed: StrictBool

    @model_validator(mode='after')
    def explicit(self):
        if not self.confirmed:raise ValueError('Conferma la pubblicazione della versione approvata')
        return self


@router.post('/api/portal/reviews/{item_id}/publish')
def publish(item_id: str, body: Publish, account: Account):
    from .reviews import Proposal,get_review
    from .evidence import require_complete
    require_role(account,'admin','reviewer');limiter.check('publish:'+account['id'],10,60)
    try:
        with transaction() as cursor:
            item=get_review(cursor,item_id,account)
            if item['version']!=body.version or item['state']!='approved':raise HTTPException(409,'Versione approvata corrente richiesta')
            if item['approved_by']!=account['id']:raise HTTPException(403,'La pubblicazione spetta al secondo revisore che ha approvato')
            evidence,source_sha=require_complete(cursor,item,Proposal.model_validate(json_value(item['proposal'])))
            output=cursor.var(str,size=32)
            cursor.callproc('hp_publication_api.publish_review',[item_id,body.version,account['id'],source_sha,evidence['evidence_sha256'],output])
            result=query(cursor,'SELECT * FROM hp_publication_public WHERE id=:id',{'id':output.getvalue()})[0]
        return {'publication':result,'notifications_committed_with_publication':True,'course_tables_changed':False}
    except oracledb.Error as error:db_failure(error)


@router.get('/api/publications/references')
def publication_references():
    return {'structures':public_db.query('SELECT codice code,denominazione name FROM struttura ORDER BY denominazione'),
            'principles':public_db.query('SELECT id,nome name FROM principio_attivo WHERE EXISTS(SELECT 1 FROM indicazione i WHERE i.principio_id=principio_attivo.id) ORDER BY nome')}


@router.get('/api/publications')
def publications(offset: int=Query(default=0,ge=0,le=100000),before_revision: int | None=None):
    if before_revision is not None and not 1<=before_revision<=10**15:raise HTTPException(422,'Versione non valida')
    rows=public_db.query('SELECT * FROM hp_publication_public WHERE (:before_revision IS NULL OR NVL(withdrawn_revision,revision)<:before_revision) ORDER BY NVL(withdrawn_revision,revision) DESC OFFSET :offset ROWS FETCH NEXT 51 ROWS ONLY',{'offset':offset,'before_revision':before_revision})
    revision=public_db.query('SELECT revision FROM hp_publication_clock WHERE id=1')[0]['revision']
    return {'items':rows[:50],'has_more':len(rows)>50,'revision':revision,'offset':offset,
            'scope':'Versioni regolatorie pubblicate sulla piattaforma. Tabelle originali del dataset del corso conservate.'}


@router.get('/api/publications/{publication_id}')
def publication_detail(publication_id: str):
    rows=public_db.query('SELECT * FROM hp_publication_public WHERE id=:id',{'id':publication_id})
    if not rows:raise HTTPException(404,'Pubblicazione non trovata')
    return rows[0]


class Rationale(BaseModel):
    rationale: str=Field(min_length=20,max_length=1000)

    @model_validator(mode='after')
    def meaningful(self):
        self.rationale=self.rationale.strip()
        if len(self.rationale)<20:raise ValueError('Motivazione significativa di almeno20caratteri richiesta')
        return self


class WithdrawalDecision(Rationale):
    version: int=Field(ge=1)
    approve: StrictBool


@router.get('/api/portal/withdrawals')
def withdrawal_requests(account: Account):
    require_role(account,'admin','reviewer')
    return portal_db.query('''SELECT w.*,p.revision publication_revision,p.structure_name,p.principle_name,p.source_sha256
        FROM hp_withdrawal w JOIN hp_publication_public p ON p.id=w.publication_id ORDER BY w.created_at DESC FETCH FIRST 100 ROWS ONLY''')


@router.post('/api/portal/publications/{publication_id}/withdrawals',status_code=201)
def request_withdrawal(publication_id: str,body: Rationale,account: Account):
    require_role(account,'admin','reviewer');limiter.check('withdraw-request:'+account['id'],10,60)
    try:
        with transaction() as cursor:
            output=cursor.var(str,size=32)
            cursor.callproc('hp_publication_api.request_withdrawal',[publication_id,account['id'],clob_value(cursor,body.rationale),output])
            result={'id':output.getvalue(),'state':'pending','version':1}
        return result
    except oracledb.Error as error:db_failure(error)


@router.patch('/api/portal/withdrawals/{item_id}')
def decide_withdrawal(item_id: str,body: WithdrawalDecision,account: Account):
    require_role(account,'admin','reviewer');limiter.check('withdraw-decision:'+account['id'],10,60)
    try:
        with transaction() as cursor:
            cursor.callproc('hp_publication_api.decide_withdrawal',[item_id,body.version,account['id'],int(body.approve),clob_value(cursor,body.rationale)])
        return {'state':'approved' if body.approve else 'rejected','version':body.version+1}
    except oracledb.Error as error:db_failure(error)


@router.get('/api/portal/notifications')
def notifications(account: Account,offset: int=Query(default=0,ge=0,le=100000),before_revision: int | None=None):
    if before_revision is not None and not 1<=before_revision<=10**15:raise HTTPException(422,'Versione non valida')
    rows=portal_db.query('''SELECT n.id,n.title,n.body,n.created_at,n.read_at,e.kind,e.revision,e.publication_id
        FROM hp_notification n JOIN hp_publication_event e ON e.id=n.event_id
        WHERE n.account_id=:actor AND (:before_revision IS NULL OR e.revision<:before_revision) ORDER BY e.revision DESC OFFSET :offset ROWS FETCH NEXT 51 ROWS ONLY''',{'actor':account['id'],'offset':offset,'before_revision':before_revision})
    unread=portal_db.query('SELECT COUNT(*) n FROM hp_notification WHERE account_id=:actor AND read_at IS NULL',{'actor':account['id']})[0]['n']
    return {'items':rows[:50],'has_more':len(rows)>50,'unread':unread,'offset':offset}


@router.patch('/api/portal/notifications/{item_id}/read')
def mark_read(item_id: str,account: Account):
    with transaction() as cursor:
        cursor.execute('UPDATE hp_notification SET read_at=COALESCE(read_at,SYS_EXTRACT_UTC(SYSTIMESTAMP)) WHERE id=:id AND account_id=:actor',{'id':item_id,'actor':account['id']})
        if cursor.rowcount!=1:raise HTTPException(404,'Avviso non trovato')
    return {'status':'read'}
