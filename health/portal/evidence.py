"""Field-level provenance and explicit human attestations, bound to review versions."""
import hashlib
import json
import unicodedata
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator

from .router import Account, require_role
from .security import limiter
from .sources import source_bytes, extract
from .store import audit, json_value, portal_db, query, transaction, uid, clob_value

router = APIRouter(prefix='/api/portal/reviews', tags=['Riscontro dei campi'])
FIELDS = {'structure': 'Struttura', 'principle_id': 'Principio attivo', 'indication': 'Indicazione',
          'starts': 'Data di efficacia', 'ends': 'Data finale', 'operation': 'Operazione', 'target_authorization_id': 'ID interno da chiudere: motivare la corrispondenza con la fonte'}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, default=str)


def proposal_hash(proposal):
    return hashlib.sha256(canonical(proposal.model_dump(mode='json')).encode()).hexdigest()


def required_fields(proposal):
    return [field for field in FIELDS if (field != 'ends' or proposal.ends is not None)
            and (field != 'target_authorization_id' or proposal.operation == 'close')]


def normalize_quote(value):
    return ' '.join(unicodedata.normalize('NFKC', value).split()).casefold()


def evidence_summary(cursor, item):
    from .reviews import Proposal
    proposal = Proposal.model_validate(json_value(item['proposal']))
    rows = query(cursor, 'SELECT * FROM hp_review_evidence WHERE review_id=:id ORDER BY field_name', {'id': item['id']})
    digest = proposal_hash(proposal)
    values = proposal.model_dump(mode='json')
    valid = {row['field_name'] for row in rows if row['proposal_sha256'] == digest
             and row['source_act_id'] == proposal.source_act_id and row['verified_by'] == item['author_id']
             and json_value(row['value_json']).get('value') == values.get(row['field_name'])}
    missing = [field for field in required_fields(proposal) if field not in valid]
    # The source SHA is compared to the actual curated original on submit/approve.
    snapshot = [{key: row[key] for key in ('field_name','proposal_sha256','value_json','source_act_id','source_sha256',
                 'page_number','method','quotation','explanation','verified_by','extraction_truncated')} for row in rows]
    return {'items': rows, 'required_fields': required_fields(proposal), 'missing_fields': missing,
            'complete': not missing, 'proposal_sha256': digest,
            'evidence_sha256': hashlib.sha256(canonical(snapshot).encode()).hexdigest(),
            'field_labels': FIELDS, 'confidence': None,
            'notice': 'Riscontro umano dichiarato. Nessun punteggio automatico certifica la correttezza semantica.'}


def original(proposal, cursor=None):
    lookup = portal_db.query if cursor is None else lambda sql, binds: query(cursor, sql, binds)
    rows = lookup('SELECT file_origine FROM health.atto WHERE id=:id', {'id': proposal.source_act_id})
    if not rows or not rows[0]['file_origine']:
        raise HTTPException(422, 'Il riscontro richiede un atto originale censito')
    return source_bytes(rows[0]['file_origine'])


def require_complete(cursor, item, proposal):
    result = evidence_summary(cursor, item)
    if not result['complete']:
        raise HTTPException(409, 'Completa il riscontro dei campi: ' + ', '.join(result['missing_fields']))
    _, digest = original(proposal, cursor)
    if any(row['source_sha256'] != digest for row in result['items']):
        raise HTTPException(409, 'La fonte non coincide con quella dei riscontri. Ripeti la verifica.')
    return result, digest


class Evidence(BaseModel):
    model_config = ConfigDict(extra='forbid')
    version: int = Field(ge=1)
    field: Literal['structure','principle_id','indication','starts','ends','operation','target_authorization_id']
    source_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    page: int = Field(ge=1, le=100)
    method: Literal['text','ocr','visual']
    quotation: str = Field(min_length=5, max_length=2000)
    explanation: str = Field(min_length=20, max_length=1000)
    confirmed: StrictBool

    @field_validator('quotation','explanation')
    @classmethod
    def meaningful(cls, value, info):
        value = value.strip()
        if len(value) < (20 if info.field_name == 'explanation' else 5):
            raise ValueError('Citazione e motivazione significative richieste')
        return value

    @field_validator('confirmed')
    @classmethod
    def affirmative(cls, value):
        if value is not True:
            raise ValueError('Confronta pagina e valore prima di confermare')
        return value


@router.get('/{item_id}/evidence')
def list_evidence(item_id: str, account: Account):
    from .reviews import get_review
    with transaction() as cursor:
        item = get_review(cursor, item_id, account)
        result = evidence_summary(cursor, item)
        result.update(version=item['version'], state=item['state'])
        return result


@router.post('/{item_id}/evidence')
def save_evidence(item_id: str, body: Evidence, account: Account):
    from .reviews import Proposal, get_review
    require_role(account, 'admin', 'reviewer')
    with transaction() as cursor:
        item = get_review(cursor, item_id, account)
    if item['author_id'] != account['id'] or item['state'] != 'draft':
        raise HTTPException(403, 'Solo l’autore può confermare i campi di una propria bozza')
    if item['version'] != body.version:
        raise HTTPException(409, 'La bozza è cambiata. Ricarica prima di confermare.')
    proposal = Proposal.model_validate(json_value(item['proposal']))
    if body.field not in required_fields(proposal):
        raise HTTPException(422, 'Campo non applicabile alla proposta')
    raw, digest = original(proposal)
    if body.source_sha256 != digest:
        raise HTTPException(409, 'Hash della fonte non coincidente. Riapri il documento originale.')
    operation = 'render' if body.method == 'visual' else body.method
    limiter.check('source-read:' + account['id'], 30, 60)
    extracted = extract(raw, digest, operation, body.page)
    if body.method != 'visual' and normalize_quote(body.quotation) not in normalize_quote(extracted['text']):
        raise HTTPException(422, 'La citazione non compare nel testo della pagina. Correggila o usa il riscontro visivo motivato.')
    payload = {'review_id': item_id, 'field_name': body.field, 'proposal_sha256': proposal_hash(proposal),
               'value_json': canonical({'value': proposal.model_dump(mode='json')[body.field]}), 'source_act_id': proposal.source_act_id,
               'source_sha256': digest, 'page_number': body.page, 'method': body.method, 'quotation': body.quotation,
               'explanation': body.explanation, 'verified_by': account['id'],
               'extraction_truncated': int(extracted.get('truncated', False))}
    with transaction() as cursor:
        current = get_review(cursor, item_id, account, True)
        if current['version'] != body.version or current['state'] != 'draft' or current['author_id'] != account['id']:
            raise HTTPException(409, 'La bozza è cambiata durante il riscontro. Ricarica.')
        if proposal_hash(Proposal.model_validate(json_value(current['proposal']))) != payload['proposal_sha256']:
            raise HTTPException(409, 'La proposta non coincide più con il riscontro')
        # Recheck local immutable source after OCR, without holding a DB lock during inference.
        _, current_digest = original(proposal, cursor)
        if current_digest != digest:
            raise HTTPException(409, 'La fonte è cambiata durante il riscontro')
        previous = query(cursor, 'SELECT * FROM hp_review_evidence WHERE review_id=:id AND field_name=:field', {'id': item_id, 'field': body.field})
        cursor.execute('DELETE FROM hp_review_evidence WHERE review_id=:review_id AND field_name=:field_name',
                       {'review_id': item_id, 'field_name': body.field})
        names = list(payload)
        bindings={**payload,'quotation':clob_value(cursor,payload['quotation']),'explanation':clob_value(cursor,payload['explanation'])}
        cursor.execute('INSERT INTO hp_review_evidence(' + ','.join(names) + ') VALUES(' + ','.join(':' + name for name in names) + ')', bindings)
        version = body.version + 1
        cursor.execute('UPDATE hp_review SET version=:version WHERE id=:id', {'version': version, 'id': item_id})
        snapshot = canonical({'before': previous, 'after': payload})
        cursor.execute('''INSERT INTO hp_review_evidence_history(id,review_id,review_version,field_name,snapshot,actor_id)
            VALUES(:id,:review,:version,:field,:snapshot,:actor)''',
            {'id': uid(), 'review': item_id, 'version': version, 'field': body.field, 'snapshot': clob_value(cursor,snapshot), 'actor': account['id']})
        audit(cursor, account['id'], 'review.field.confirm', item_id,
              canonical({'field': body.field, 'version': version, 'sha256': digest, 'page': body.page, 'method': body.method}))
    return {'version': version, 'field': body.field, 'source_sha256': digest, 'page': body.page,
            'human_confirmed': True, 'automatic_semantic_verification': False}
