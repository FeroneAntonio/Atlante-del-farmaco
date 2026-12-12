import base64
import json
import logging
import os
import re
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated, Literal

import oracledb
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import Response as FileResponse
from pydantic import BaseModel, Field, StringConstraints, ValidationError, field_validator, model_validator

from .security import (cf_values, check_origin, cipher, client_key, digest, limiter,
                       normalized_email, password_hash, password_matches)
from .store import audit, portal_db, query, transaction, uid, lock_account
from .pairing import issue_pairing,cancel_pairing,create_paired_delegation
from .mfa_security import staff_mfa_required, verify_second_factor
from health.documents import validate_document

router = APIRouter(prefix='/api/portal', tags=['Portale riservato'])
COOKIE = 'health_session'
PUBLIC_FIELDS = 'id,email,display_name,role,patient_code,clinician_code,director_structure,demo_mode'
DUMMY_HASH = password_hash('unused-password-for-timing-only')


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def demo_allows(account, method, path):
    if path == '/api/portal/logout' and method == 'POST':
        return True
    if method != 'GET':
        return False
    if path in ('/api/portal/me', '/api/portal/saved'):
        return True
    role = account['role']
    if role == 'patient':
        return path == '/api/portal/clinical/' + account['id']
    if role == 'pharmacist':
        return bool(re.fullmatch(r'/api/portal/sources(?:/\d+/(?:metadata|pages/\d+/(?:text|render|ocr)))?', path))
    if role == 'director':
        return path in {
            '/api/analisi/accesso', '/api/filtri', '/api/indicatori', '/api/pazienti-spesa',
            '/api/spesa', '/api/andamento', '/api/conformita', '/api/recepimenti',
            '/api/registri', '/api/erogazioni-struttura',
        }
    return False


def current_account(request: Request):
    token = request.cookies.get(COOKIE, '')
    if not token or len(token) > 100:
        raise HTTPException(401, 'Accedi alla tua area personale')
    rows = portal_db.query(f'''SELECT {','.join('a.'+x for x in PUBLIC_FIELDS.split(','))}, s.csrf_hash, s.factor_level
        FROM hp_session s JOIN hp_account a ON a.id=s.account_id
        WHERE s.token_hash=:token AND s.expires_at>SYS_EXTRACT_UTC(SYSTIMESTAMP) AND a.disabled=0''', {'token': digest(token)})
    if not rows:
        raise HTTPException(401, 'Sessione scaduta. Accedi di nuovo.')
    account = rows[0]
    if account.get('demo_mode') and not demo_allows(account, request.method, request.url.path):
        raise HTTPException(403, 'Funzione non disponibile con un accesso dimostrativo.')
    if request.method not in ('GET', 'HEAD', 'OPTIONS'):
        check_origin(request)
        csrf = request.headers.get('x-csrf-token', '')
        if not csrf or not secrets.compare_digest(digest(csrf), account['csrf_hash']):
            raise HTTPException(403, 'Token di sicurezza mancante o scaduto')
    return account


Account = Annotated[dict, Depends(current_account)]


def require_role(account, *roles):
    if account['role'] not in roles:
        raise HTTPException(403, 'Il tuo ruolo non consente questa operazione')
    if staff_mfa_required(account['role']) and account.get('factor_level',1)<2:
        raise HTTPException(403,'Attiva o verifica l’autenticazione a due fattori nella sezione Protezione')


class Registration(BaseModel):
    email: str = Field(max_length=254)
    display_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=12, max_length=128)
    invite: str | None = Field(default=None, max_length=100)
    profile: Literal['member', 'patient', 'pharmacist', 'clinician', 'reviewer', 'director'] = 'member'

    @field_validator('invite', mode='before')
    @classmethod
    def normalize_invite(cls, value):
        return (value.strip() or None) if isinstance(value, str) else value

    @field_validator('display_name')
    @classmethod
    def meaningful_name(cls,value):
        value=value.strip()
        if len(value)<2:
            raise ValueError('Scrivere il nome da mostrare')
        return value


class Login(BaseModel):
    code: str | None = Field(default=None,max_length=40)
    identifier: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


def issue_session(cursor, account_id, response, *, factor_level=1):
    lock_account(cursor,account_id)
    token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    cursor.execute('DELETE FROM hp_session WHERE expires_at < SYS_EXTRACT_UTC(SYSTIMESTAMP)')
    # Un massimo di cinque sessioni attive per account.
    cursor.execute('''DELETE FROM hp_session WHERE token_hash IN (
      SELECT token_hash FROM hp_session WHERE account_id=:id ORDER BY created_at DESC OFFSET 4 ROWS)''', {'id': account_id})
    cursor.execute('INSERT INTO hp_session(token_hash,account_id,csrf_hash,expires_at,factor_level) VALUES(:token,:account,:csrf,:expires,:factor_level)',
                   dict(token=digest(token), account=account_id, csrf=digest(csrf), expires=utcnow()+timedelta(hours=8),factor_level=factor_level))
    secure = os.getenv('APP_ENV') == 'production'
    response.set_cookie(COOKIE, token, max_age=28800, httponly=True, secure=secure, samesite='strict', path='/')
    response.set_cookie('health_csrf', csrf, max_age=28800, secure=secure, samesite='strict', path='/')
    response.headers['Cache-Control'] = 'no-store'
    return csrf


@router.post('/register', status_code=201)
def register(body: Registration, request: Request, response: Response):
    check_origin(request)
    limiter.check('register:'+client_key(request), 6, 3600)
    email = normalized_email(body.email)
    account_id = uid()
    encoded = password_hash(body.password)
    try:
        with transaction() as cursor:
            invite = None
            if body.invite:
                rows = query(cursor, '''SELECT * FROM hp_invite WHERE token_hash=:token
                    AND email=:email AND used_at IS NULL AND expires_at>SYS_EXTRACT_UTC(SYSTIMESTAMP) FOR UPDATE''',
                    dict(token=digest(body.invite), email=email))
                if not rows:
                    raise HTTPException(422, 'Invito non valido, scaduto o associato a un’altra email')
                invite = rows[0]
                if body.profile != 'member' and invite['role'] != body.profile:
                    raise HTTPException(422, 'Il profilo scelto non corrisponde al codice invito.')
            data = dict(id=account_id,email=email,name=body.display_name.strip(),password=encoded,
                        role=invite['role'] if invite else 'member',
                        patient=invite['patient_code'] if invite else None,
                        clinician=invite['clinician_code'] if invite else None,
                        director=invite['director_structure'] if invite else None,
                        cf_lookup=invite['cf_lookup'] if invite else None,
                        cf_cipher=invite['cf_cipher'] if invite else None)
            cursor.execute('''INSERT INTO hp_account(id,email,display_name,password_hash,role,patient_code,clinician_code,director_structure,cf_lookup,cf_cipher)
                VALUES(:id,:email,:name,:password,:role,:patient,:clinician,:director,:cf_lookup,:cf_cipher)''', data)
            if invite:
                cursor.execute('UPDATE hp_invite SET used_at=SYS_EXTRACT_UTC(SYSTIMESTAMP) WHERE token_hash=:token', {'token':digest(body.invite)})
            csrf = issue_session(cursor, account_id, response)
            audit(cursor, account_id, 'account.register', account_id)
    except oracledb.IntegrityError:
        raise HTTPException(409, 'Registrazione non disponibile per questi dati') from None
    return {'id':account_id, 'csrf':csrf, 'role':data['role']}


@router.post('/login')
def login(body: Login, request: Request, response: Response):
    check_origin(request)
    limiter.check('login-ip:'+client_key(request), 20, 900)
    identifier = body.identifier.strip().lower()
    if '@' in identifier:
        sql, binds = 'email=:value', {'value':normalized_email(identifier)}
    else:
        lookup, _ = cf_values(identifier)
        sql, binds = 'cf_lookup=:value', {'value':lookup}
    rows = portal_db.query(f'SELECT id,password_hash,disabled FROM hp_account WHERE {sql}', binds)
    identity = rows[0]['id'] if rows else digest(identifier)
    limiter.check('login-account-ip:'+identity+':'+client_key(request), 8, 900)
    valid = password_matches(body.password, rows[0]['password_hash'] if rows else DUMMY_HASH)
    if not rows or not valid or rows[0]['disabled']:
        raise HTTPException(401, 'Credenziali non valide')
    with transaction() as cursor:
        locked=query(cursor,'SELECT password_hash,disabled FROM hp_account WHERE id=:id FOR UPDATE',{'id':rows[0]['id']})
        if not locked or locked[0]['disabled'] or not secrets.compare_digest(locked[0]['password_hash'],rows[0]['password_hash']):
            raise HTTPException(401,'Credenziali non valide o modificate. Accedi di nuovo.')
        factor=verify_second_factor(cursor,rows[0]['id'],body.code)
        csrf = issue_session(cursor, rows[0]['id'], response,factor_level=2 if factor else 1)
        audit(cursor, rows[0]['id'], 'session.login', rows[0]['id'])
    return {'csrf':csrf}


@router.get('/me')
def me(account: Account):
    return {k:v for k,v in account.items() if k != 'csrf_hash'}


@router.post('/logout')
def logout(request: Request, response: Response, account: Account):
    with transaction() as cursor:
        cursor.execute('DELETE FROM hp_session WHERE token_hash=:token', {'token':digest(request.cookies[COOKIE])})
        audit(cursor, account['id'], 'session.logout', account['id'])
    response.delete_cookie(COOKIE, path='/')
    response.delete_cookie('health_csrf', path='/')
    return {'status':'ok'}


class Invite(BaseModel):
    email: str = Field(max_length=254)
    role: Literal['member','patient','pharmacist','clinician','reviewer','director','admin']
    patient_code: str | None = Field(default=None, max_length=100)
    clinician_code: str | None = Field(default=None, max_length=100)
    director_structure: str | None = Field(default=None, max_length=100)
    codice_fiscale: str | None = Field(default=None, max_length=16)

    @model_validator(mode='after')
    def coherent_role(self):
        self.patient_code=(self.patient_code or '').strip() or None
        self.clinician_code=(self.clinician_code or '').strip() or None
        self.director_structure = (self.director_structure or '').strip() or None
        if (self.role == 'director') != bool(self.director_structure):
            raise ValueError('Il direttore richiede una struttura verificata')
        if self.role=='patient' and (not self.patient_code or self.clinician_code):
            raise ValueError('Il profilo paziente richiede solo un codice paziente verificato')
        if self.role=='clinician' and (not self.clinician_code or self.patient_code):
            raise ValueError('Il profilo medico richiede solo un codice medico verificato')
        if self.role not in ('patient','clinician') and (self.patient_code or self.clinician_code):
            raise ValueError('Il ruolo selezionato non prevede associazioni cliniche')
        return self


@router.post('/invites', status_code=201)
def invite(body: Invite, account: Account):
    require_role(account, 'admin')
    if body.role == 'patient' and not body.patient_code:
        raise HTTPException(422, 'Associare un paziente verificato')
    if body.role == 'clinician' and not body.clinician_code:
        raise HTTPException(422, 'Associare un medico verificato')
    token = secrets.token_urlsafe(32)
    lookup, encrypted = cf_values(body.codice_fiscale) if body.codice_fiscale else (None,None)
    with transaction() as cursor:
        if body.director_structure and not query(cursor, 'SELECT codice FROM health.struttura WHERE codice=:code', {'code': body.director_structure}):
            raise HTTPException(422, 'Struttura assente dal dataset')
        cursor.execute('''INSERT INTO hp_invite(token_hash,email,role,patient_code,clinician_code,director_structure,cf_lookup,cf_cipher,created_by,expires_at)
            VALUES(:token,:email,:role,:patient,:clinician,:director,:lookup,:encrypted,:actor,:expires)''',
            dict(token=digest(token),email=normalized_email(body.email),role=body.role,
                 patient=body.patient_code,clinician=body.clinician_code,director=body.director_structure,lookup=lookup,encrypted=encrypted,
                 actor=account['id'],expires=utcnow()+timedelta(days=7)))
        audit(cursor, account['id'], 'invite.create', digest(token))
    return {'invite':token,'expires_in_days':7,'delivery':'Condividere privatamente con il destinatario; non viene inviata alcuna email automaticamente.'}


class Ticket(BaseModel):
    kind: Literal['bug','data','support','care','claim'] = 'bug'
    title: str = Field(min_length=5,max_length=160)
    body: str = Field(min_length=10,max_length=12000)


@router.get('/tickets')
def tickets(account: Account):
    staff = account['role'] in ('admin','reviewer') and (not staff_mfa_required(account['role']) or account.get('factor_level',1)>=2)
    assigned_access=account['role'] in ('admin','reviewer','clinician') and (not staff_mfa_required(account['role']) or account.get('factor_level',1)>=2)
    return portal_db.query('''SELECT id,account_id,kind,title,state,assigned_to,created_at,updated_at FROM hp_ticket
        WHERE (:staff=1 OR account_id=:actor OR (assigned_to=:actor AND :assigned_access=1)) ORDER BY updated_at DESC FETCH FIRST 100 ROWS ONLY''',
        dict(staff=int(staff),actor=account['id'],assigned_access=int(assigned_access)))


@router.post('/tickets', status_code=201)
def create_ticket(body: Ticket, account: Account):
    limiter.check('ticket:'+account['id'],10,3600)
    ticket_id = uid()
    with transaction() as cursor:
        cursor.execute('INSERT INTO hp_ticket(id,account_id,kind,title,body) VALUES(:id,:actor,:kind,:title,:body)',
                       dict(id=ticket_id,actor=account['id'],**body.model_dump()))
        audit(cursor,account['id'],'ticket.create',ticket_id)
    return {'id':ticket_id}


def ticket_access(cursor,ticket_id,account):
    rows=query(cursor,'SELECT * FROM hp_ticket WHERE id=:id',{'id':ticket_id})
    if not rows:
        raise HTTPException(404,'Richiesta non trovata')
    item=rows[0]
    if item['account_id']==account['id']:
        return item
    if item['assigned_to']==account['id'] and account['role'] in ('admin','reviewer','clinician'):
        require_role(account,'admin','reviewer','clinician')
        return item
    if account['role'] in ('admin','reviewer'):
        require_role(account,'admin','reviewer')
        return item
    raise HTTPException(404,'Richiesta non trovata')


@router.get('/tickets/{ticket_id}')
def ticket_detail(ticket_id: str, account: Account):
    with transaction() as cursor:
        item = ticket_access(cursor,ticket_id,account)
        item['comments'] = query(cursor,'SELECT account_id,body,created_at FROM hp_comment WHERE ticket_id=:id ORDER BY created_at',{'id':ticket_id})
    return item


class TicketUpdate(BaseModel):
    state: Literal['open','triaged','in_progress','resolved','closed']
    assigned_to: str | None = Field(default=None,max_length=32)


@router.patch('/tickets/{ticket_id}')
def update_ticket(ticket_id: str,body: TicketUpdate,account: Account):
    require_role(account,'admin','reviewer','clinician')
    limiter.check('ticket-update:'+account['id'],60,3600)
    with transaction() as cursor:
        cursor.execute('SELECT id FROM hp_ticket WHERE id=:id FOR UPDATE',{'id':ticket_id})
        if not cursor.fetchone(): raise HTTPException(404,'Richiesta non trovata')
        item=ticket_access(cursor,ticket_id,account)
        if account['role']=='clinician':
            if item['assigned_to']!=account['id'] or 'assigned_to' in body.model_fields_set or body.state not in ('in_progress','resolved'):
                raise HTTPException(403,'Puoi lavorare soltanto sulle richieste assegnate a te')
        transitions={'open':{'triaged','in_progress','closed'},'triaged':{'in_progress','closed'},
                     'in_progress':{'resolved','triaged'},'resolved':{'closed','in_progress'},'closed':{'open'}}
        if body.state!=item['state'] and body.state not in transitions[item['state']]:
            raise HTTPException(409,'Passaggio di stato non consentito')
        assigned=item['assigned_to']
        if 'assigned_to' in body.model_fields_set:
            assigned=body.assigned_to
            if assigned:
                rows=query(cursor,"SELECT id FROM hp_account WHERE id=:id AND role IN('admin','reviewer','clinician') AND disabled=0",{'id':assigned})
                if not rows:
                    raise HTTPException(422,'Assegna la richiesta a un operatore verificato attivo')
        cursor.execute('UPDATE hp_ticket SET state=:state,assigned_to=:assigned_to,updated_at=SYS_EXTRACT_UTC(SYSTIMESTAMP) WHERE id=:id',
                       dict(id=ticket_id,state=body.state,assigned_to=assigned))
        audit(cursor,account['id'],'ticket.update',ticket_id,body.state)
    return {'status':'ok'}


@router.get('/staff')
def staff_lookup(account: Account,email: str):
    require_role(account,'admin','reviewer')
    return portal_db.query("SELECT id,display_name,role FROM hp_account WHERE email=:email AND role IN('admin','reviewer','clinician') AND disabled=0",{'email':normalized_email(email)})


class Comment(BaseModel):
    body: str = Field(min_length=1,max_length=2000)

    @field_validator('body')
    @classmethod
    def meaningful(cls,value):
        if not value.strip():
            raise ValueError('Scrivere un messaggio')
        return value.strip()


@router.post('/tickets/{ticket_id}/comments',status_code=201)
def add_comment(ticket_id: str,body: Comment,account: Account):
    limiter.check('comment:'+account['id'],20,3600)
    with transaction() as cursor:
        cursor.execute('SELECT id FROM hp_ticket WHERE id=:id FOR UPDATE', {'id':ticket_id})
        if not cursor.fetchone(): raise HTTPException(404,'Richiesta non trovata')
        ticket_access(cursor,ticket_id,account)
        count=query(cursor,'SELECT COUNT(*) n FROM hp_comment WHERE ticket_id=:id',{'id':ticket_id})[0]['n']
        if count>=100:
            raise HTTPException(409,'Limite messaggi della richiesta raggiunto')
        cursor.execute('INSERT INTO hp_comment(id,ticket_id,account_id,body) VALUES(:id,:ticket,:actor,:body)',
                       dict(id=uid(),ticket=ticket_id,actor=account['id'],body=body.body))
        cursor.execute('UPDATE hp_ticket SET updated_at=SYS_EXTRACT_UTC(SYSTIMESTAMP) WHERE id=:id',{'id':ticket_id})
    return {'status':'ok'}


class Saved(BaseModel):
    kind: Literal['structure','question','alert','search']
    label: str = Field(min_length=1,max_length=200)
    payload: dict


class SavedSearch(BaseModel, extra='forbid'):
    section: Literal['pharmacy', 'research']
    query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


@router.get('/saved')
def saved(account: Account):
    return portal_db.query('SELECT id,kind,label,payload,created_at FROM hp_saved WHERE account_id=:id ORDER BY created_at DESC', {'id':account['id']})


@router.post('/saved',status_code=201)
def create_saved(body: Saved,account: Account):
    if body.kind=='alert':
        from .publications import AlertFilter
        try:filters=AlertFilter.model_validate(body.payload)
        except ValidationError:raise HTTPException(422,'Scegli una struttura o un principio validi per l’avviso') from None
        if filters.structure and not portal_db.query('SELECT codice FROM health.struttura WHERE codice=:code',{'code':filters.structure}):
            raise HTTPException(422,'Struttura regolatoria non trovata nel dataset')
        if filters.principle_id and not portal_db.query('SELECT id FROM health.principio_attivo WHERE id=:id',{'id':filters.principle_id}):
            raise HTTPException(422,'Principio attivo non trovato')
        body.payload=filters.model_dump()
    if body.kind == 'search':
        try:
            search = SavedSearch.model_validate(body.payload)
        except ValidationError:
            raise HTTPException(422, 'Indica la sezione e un termine di ricerca valido') from None
        body.payload = search.model_dump()
        body.label = search.query.encode('utf-8')[:200].decode('utf-8', errors='ignore')
    payload = json.dumps(body.payload,ensure_ascii=False)
    if len(payload)>8000:
        raise HTTPException(413,'Preferenza troppo grande')
    item_id=uid()
    with transaction() as cursor:
        lock_account(cursor,account['id'])
        count=query(cursor,'SELECT COUNT(*) n FROM hp_saved WHERE account_id=:id',{'id':account['id']})[0]['n']
        if count>=100:
            raise HTTPException(409,'Limite di 100 elementi salvati raggiunto')
        cursor.execute('INSERT INTO hp_saved(id,account_id,kind,label,payload) VALUES(:id,:actor,:kind,:label,:payload)',
                       dict(id=item_id,actor=account['id'],kind=body.kind,label=body.label,payload=payload))
    return {'id':item_id}


@router.delete('/saved/{item_id}')
def delete_saved(item_id: str,account: Account):
    with transaction() as cursor:
        cursor.execute('DELETE FROM hp_saved WHERE id=:id AND account_id=:actor',dict(id=item_id,actor=account['id']))
        if not cursor.rowcount:
            raise HTTPException(404,'Elemento non trovato')
    return {'status':'ok'}


class Delegation(BaseModel):
    email: str = Field(max_length=254)
    recipient_code: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$")
    days: int = Field(default=7,ge=1,le=90)


@router.get('/delegations')
def delegations(account: Account):
    return portal_db.query('''SELECT d.id,d.owner_id,d.delegate_id,a.display_name,d.expires_at,d.revoked_at,
        CASE WHEN d.pairing_hash IS NOT NULL THEN 1 ELSE 0 END recipient_confirmed
        FROM hp_delegation d JOIN hp_account a ON a.id=d.delegate_id
        WHERE d.owner_id=:id OR d.delegate_id=:id ORDER BY d.created_at DESC''',{'id':account['id']})


@router.post('/delegations/pairing',status_code=201)
def pairing_code(account: Account):
    return issue_pairing(account)


@router.delete('/delegations/pairing')
def revoke_pairing_code(account: Account):
    return cancel_pairing(account)


@router.post('/delegations',status_code=201)
def create_delegation(body: Delegation,account: Account):
    return create_paired_delegation(body,account)


@router.delete('/delegations/{item_id}')
def revoke_delegation(item_id: str,account: Account):
    with transaction() as cursor:
        cursor.execute('UPDATE hp_delegation SET revoked_at=SYS_EXTRACT_UTC(SYSTIMESTAMP) WHERE id=:id AND owner_id=:owner',dict(id=item_id,owner=account['id']))
        if not cursor.rowcount:
            raise HTTPException(404,'Delega non trovata')
        audit(cursor,account['id'],'delegation.revoke',item_id)
    return {'status':'ok'}


class Emergency(BaseModel):
    codice_fiscale: str = Field(min_length=16,max_length=16)
    reason: str = Field(min_length=30,max_length=1000)

    @field_validator('reason')
    @classmethod
    def meaningful_reason(cls,value):
        value=value.strip()
        if len(value)<30 or len(value.split())<4:
            raise ValueError('Descrivere una motivazione concreta di almeno 30 caratteri')
        return value


@router.post('/emergencies',status_code=201)
def create_emergency(body: Emergency,account: Account):
    require_role(account,'clinician')
    if not account['clinician_code']:
        raise HTTPException(403,'Profilo medico non verificato')
    lookup,_=cf_values(body.codice_fiscale)
    limiter.check('emergency:'+account['id'],5,3600)
    with transaction() as cursor:
        rows=query(cursor,"SELECT id FROM hp_account WHERE cf_lookup=:cf AND patient_code IS NOT NULL AND disabled=0",{'cf':lookup})
        if not rows:
            raise HTTPException(404,'Profilo sanitario non disponibile')
        item_id=uid()
        cursor.execute('INSERT INTO hp_emergency(id,clinician_id,patient_id,reason_cipher,expires_at) VALUES(:id,:actor,:patient,:reason,:expires)',
            dict(id=item_id,actor=account['id'],patient=rows[0]['id'],reason=cipher().encrypt(body.reason.encode()).decode(),expires=utcnow()+timedelta(minutes=30)))
        audit(cursor,account['id'],'emergency.open',rows[0]['id'],item_id)
    return {'id':item_id,'patient_id':rows[0]['id'],'expires_in_minutes':30,'dataset':'sintetico didattico, non FSE'}


def authorize_patient(cursor, target, account):
    rows=query(cursor,'SELECT id,patient_code,display_name FROM hp_account WHERE id=:id AND disabled=0',{'id':target})
    if not rows or not rows[0]['patient_code']:
        raise HTTPException(404,'Profilo sanitario non disponibile')
    if target==account['id']:
        return rows[0],False
    delegation=query(cursor,'''SELECT d.id FROM hp_delegation d JOIN hp_pairing p ON p.token_hash=d.pairing_hash AND p.account_id=d.delegate_id
        WHERE d.owner_id=:target AND d.delegate_id=:actor AND p.used_at IS NOT NULL
        AND d.revoked_at IS NULL AND d.expires_at>SYS_EXTRACT_UTC(SYSTIMESTAMP)''',dict(target=target,actor=account['id']))
    emergency=[]
    if account['role']=='clinician' and account['clinician_code']:
        emergency=query(cursor,'''SELECT id FROM hp_emergency WHERE patient_id=:target AND clinician_id=:actor
           AND expires_at>SYS_EXTRACT_UTC(SYSTIMESTAMP)''',dict(target=target,actor=account['id']))
    if not delegation and not emergency:
        raise HTTPException(404,'Profilo sanitario non disponibile')
    if emergency or (delegation and account['role'] in ('admin','reviewer','clinician')):
        require_role(account,account['role'])
    return rows[0],True


@router.get('/clinical/{patient_id}')
def clinical(patient_id: str,account: Account):
    with transaction() as cursor:
        target,restricted=authorize_patient(cursor,patient_id,account)
        code={'code':target['patient_code']}
        result={'dataset':'Dati sintetici della traccia. Nessun collegamento al FSE reale.',
                'name':target['display_name'],'restricted':restricted}
        result['profile']=query(cursor,'SELECT sesso,data_nascita,comune,asl FROM health.paziente WHERE codice=:code',code)
        result['diagnoses']=query(cursor,'SELECT data_diagnosi,icd,descrizione,area FROM health.diagnosi WHERE paziente_codice=:code ORDER BY data_diagnosi DESC FETCH FIRST 100 ROWS ONLY',code)
        result['plans']=query(cursor,'''SELECT p.codice,p.posologia,p.data_emissione,p.data_scadenza,s.denominazione struttura,f.nome principio
            FROM health.piano p JOIN health.struttura s ON s.codice=p.struttura_codice
            JOIN health.indicazione i ON i.codice=p.indicazione_codice
            JOIN health.principio_attivo f ON f.id=i.principio_id WHERE p.paziente_codice=:code
            ORDER BY p.data_emissione DESC FETCH FIRST 100 ROWS ONLY''',code)
        # Il paziente della visita è quello del piano.
        result['visits']=query(cursor,'''SELECT v.codice,v.data_visita,v.scala,v.valore_testo FROM health.visita v
            JOIN health.piano p ON p.codice=v.piano_codice WHERE p.paziente_codice=:code
            ORDER BY v.data_visita DESC FETCH FIRST 100 ROWS ONLY''',code)
        result['documents']=[] if account.get('demo_mode') else query(cursor,'''SELECT id,title,size_bytes,hidden,created_at FROM hp_document
            WHERE owner_id=:id AND (:restricted=0 OR hidden=0) ORDER BY created_at DESC''',dict(id=patient_id,restricted=int(restricted)))
        audit(cursor,account['id'],'clinical.read',patient_id,'restricted' if restricted else 'self')
    return result


class DocumentUpload(BaseModel):
    title: str = Field(min_length=2,max_length=160)
    content_base64: str = Field(max_length=7_000_000)
    hidden: bool = False


def document_root():
    root=Path(os.getenv('HEALTH_PRIVATE_DIR','work/private'))/'documents'
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    root.chmod(0o700)
    return root


@router.post('/documents',status_code=201)
def upload_document(body: DocumentUpload,account: Account):
    if not account['patient_code']:
        raise HTTPException(403,'Richiesto un profilo paziente verificato')
    limiter.check('upload:'+account['id'],10,3600)
    try:
        content=base64.b64decode(body.content_base64,validate=True)
    except ValueError:
        raise HTTPException(422,'File non valido') from None
    if len(content)>5*1024*1024 or not content.startswith(b'%PDF-'):
        raise HTTPException(422,'Caricare un PDF fino a 5 MB')
    checks=validate_document(content)
    item_id=uid()
    path=document_root()/(item_id+'.enc')
    encrypted=cipher().encrypt(content)
    created=False;metadata_ready=False
    try:
        with transaction() as cursor:
            lock_account(cursor,account['id'])
            count=query(cursor,'SELECT COUNT(*) n FROM hp_document WHERE owner_id=:id',{'id':account['id']})[0]['n']
            if count>=100:
                raise HTTPException(409,'Limite documenti raggiunto')
            with path.open('xb') as stream:
                created=True
                os.chmod(path,0o600)
                stream.write(encrypted)
            cursor.execute('INSERT INTO hp_document(id,owner_id,title,file_name,sha256,size_bytes,hidden) VALUES(:id,:owner,:title,:b_file,:sha,:b_size,:hidden)',
                           dict(id=item_id,owner=account['id'],title=body.title,b_file=path.name,sha=__import__('hashlib').sha256(content).hexdigest(),b_size=len(content),hidden=int(body.hidden)))
            audit(cursor,account['id'],'document.upload',item_id,json.dumps(checks))
            metadata_ready=True
    except BaseException:
        if created and not metadata_ready:
            try:path.unlink(missing_ok=True)
            except OSError:logging.getLogger(__name__).warning('File cifrato da riconciliare dopo errore di scrittura: %s',item_id)
        elif created:
            # Esito del commit incerto: conservare il file cifrato per riconciliazione.
            logging.getLogger(__name__).warning('Documento cifrato conservato per riconciliazione: %s',item_id)
        raise
    return {'id':item_id,'checks':checks}


@router.get('/documents/{document_id}')
def download_document(document_id: str,account: Account):
    with transaction() as cursor:
        rows=query(cursor,'SELECT * FROM hp_document WHERE id=:id',{'id':document_id})
        if not rows:
            raise HTTPException(404,'Documento non disponibile')
        item=rows[0]
        _,restricted=authorize_patient(cursor,item['owner_id'],account)
        if restricted and item['hidden']:
            raise HTTPException(404,'Documento non disponibile')
        path=document_root()/item['file_name']
        if not path.is_file():
            raise HTTPException(404,'Documento non disponibile')
        content=cipher().decrypt(path.read_bytes())
        audit(cursor,account['id'],'document.download',document_id)
    return FileResponse(content,media_type='application/octet-stream',headers={
        'Content-Disposition':f'attachment; filename="health-{document_id}.pdf"', 'Cache-Control':'no-store',
        'X-Content-Type-Options':'nosniff'})


class Hidden(BaseModel):
    hidden: bool


@router.patch('/documents/{document_id}')
def set_hidden(document_id: str,body: Hidden,account: Account):
    with transaction() as cursor:
        cursor.execute('UPDATE hp_document SET hidden=:hidden WHERE id=:id AND owner_id=:owner',dict(id=document_id,owner=account['id'],hidden=int(body.hidden)))
        if not cursor.rowcount:
            raise HTTPException(404,'Documento non disponibile')
        audit(cursor,account['id'],'document.visibility',document_id,str(body.hidden))
    return {'status':'ok'}


@router.get('/audit')
def access_log(account: Account):
    # Anche il paziente vede le consultazioni del proprio profilo.
    return portal_db.query('''SELECT id,actor_id,action,resource_key,detail,created_at FROM hp_audit
        WHERE actor_id=:id OR resource_key=:id
           OR resource_key IN(SELECT id FROM hp_document WHERE owner_id=:id)
           OR resource_key IN(SELECT id FROM hp_delegation WHERE owner_id=:id)
        ORDER BY created_at DESC FETCH FIRST 200 ROWS ONLY''',{'id':account['id']})
