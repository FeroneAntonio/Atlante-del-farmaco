"""Recupero con consegna privata, senza fingere un servizio email non configurato."""
import secrets
from datetime import timedelta

from fastapi import APIRouter,HTTPException,Request,Response
from pydantic import BaseModel,Field

from .mfa_router import reauthenticate,locked_account
from .mfa_security import verify_second_factor
from .router import Account,COOKIE,issue_session,require_role,utcnow
from .security import check_origin,client_key,digest,limiter,normalized_email,password_hash
from .store import audit,portal_db,query,transaction

router=APIRouter(prefix='/api/portal',tags=['Inviti e recupero account'])


class Redeem(BaseModel):
    invite: str=Field(min_length=20,max_length=100)
    password: str=Field(min_length=1,max_length=128)


@router.post('/invites/redeem')
def redeem(body: Redeem,response: Response,account: Account):
    limiter.check('redeem:'+account['id'],6,3600)
    with transaction() as cursor:
        row=reauthenticate(cursor,account['id'],body.password)
        if row['role']!='member':
            raise HTTPException(409,'Il profilo ha già un ruolo verificato. Contatta l’amministratore per una modifica.')
        invites=query(cursor,'''SELECT * FROM hp_invite WHERE token_hash=:token AND email=:email
            AND used_at IS NULL AND expires_at>SYS_EXTRACT_UTC(SYSTIMESTAMP) FOR UPDATE''',
            dict(token=digest(body.invite),email=row['email']))
        if not invites:
            raise HTTPException(422,'Invito non valido, scaduto o associato a un’altra email')
        invite=invites[0]
        cursor.execute('''UPDATE hp_account SET role=:role,patient_code=:patient_code,clinician_code=:clinician_code,
            director_structure=:director_structure,
            cf_lookup=:cf_lookup,cf_cipher=:cf_cipher WHERE id=:id''',dict(id=account['id'],role=invite['role'],
            patient_code=invite['patient_code'],clinician_code=invite['clinician_code'],
            director_structure=invite['director_structure'],cf_lookup=invite['cf_lookup'],cf_cipher=invite['cf_cipher']))
        cursor.execute('UPDATE hp_invite SET used_at=SYS_EXTRACT_UTC(SYSTIMESTAMP) WHERE token_hash=:token',{'token':digest(body.invite)})
        cursor.execute('UPDATE hp_reset SET used_at=SYS_EXTRACT_UTC(SYSTIMESTAMP) WHERE account_id=:id AND used_at IS NULL',{'id':account['id']})
        cursor.execute('DELETE FROM hp_session WHERE account_id=:id',{'id':account['id']})
        csrf=issue_session(cursor,account['id'],response,factor_level=account['factor_level'])
        audit(cursor,account['id'],'invite.redeem',account['id'],invite['role'])
    return {'role':invite['role'],'csrf':csrf,'other_sessions_revoked':True}


class ResetIssue(BaseModel):
    email: str=Field(max_length=254)


@router.post('/recovery/issue',status_code=201)
def issue_reset(body: ResetIssue,account: Account):
    require_role(account,'admin')
    limiter.check('reset-issue:'+account['id'],10,3600)
    token=secrets.token_urlsafe(32)
    with transaction() as cursor:
        rows=query(cursor,'SELECT id FROM hp_account WHERE email=:email AND disabled=0',{'email':normalized_email(body.email)})
        if not rows:
            raise HTTPException(404,'Account non disponibile')
        target=rows[0]['id']
        locked_account(cursor,target)
        cursor.execute('UPDATE hp_reset SET used_at=SYS_EXTRACT_UTC(SYSTIMESTAMP) WHERE account_id=:id AND used_at IS NULL',{'id':target})
        cursor.execute('INSERT INTO hp_reset(token_hash,account_id,created_by,expires_at) VALUES(:token,:target,:actor,:expires)',
                       dict(token=digest(token),target=target,actor=account['id'],expires=utcnow()+timedelta(minutes=30)))
        audit(cursor,account['id'],'password.reset_issue',target)
    return {'token':token,'expires_in_minutes':30,'delivery':'Verifica l’identità e consegna il codice privatamente al titolare. Nessuna email viene inviata automaticamente.'}


class ResetPassword(BaseModel):
    token: str=Field(min_length=20,max_length=100)
    new_password: str=Field(min_length=12,max_length=128)
    code: str|None=Field(default=None,max_length=40)


@router.post('/recovery/complete')
def complete_reset(body: ResetPassword,request: Request,response: Response):
    check_origin(request)
    limiter.check('recovery:'+client_key(request),6,900)
    hashed=digest(body.token)
    rows=portal_db.query('''SELECT account_id FROM hp_reset WHERE token_hash=:token AND used_at IS NULL
        AND expires_at>SYS_EXTRACT_UTC(SYSTIMESTAMP)''',{'token':hashed})
    if not rows:
        raise HTTPException(422,'Codice di recupero non valido o scaduto')
    encoded=password_hash(body.new_password)
    with transaction() as cursor:
        target=rows[0]['account_id']
        locked_account(cursor,target)
        reset=query(cursor,'''SELECT account_id FROM hp_reset WHERE token_hash=:token AND used_at IS NULL
            AND expires_at>SYS_EXTRACT_UTC(SYSTIMESTAMP) FOR UPDATE''',{'token':hashed})
        if not reset:
            raise HTTPException(422,'Codice di recupero non valido o già usato')
        verify_second_factor(cursor,target,body.code)
        cursor.execute('UPDATE hp_account SET password_hash=:password_hash WHERE id=:id',dict(id=target,password_hash=encoded))
        cursor.execute('UPDATE hp_reset SET used_at=SYS_EXTRACT_UTC(SYSTIMESTAMP) WHERE token_hash=:token',{'token':hashed})
        cursor.execute('DELETE FROM hp_session WHERE account_id=:id',{'id':target})
        audit(cursor,target,'password.reset_complete',target)
    response.delete_cookie(COOKIE,path='/');response.delete_cookie('health_csrf',path='/')
    return {'status':'ok','next':'Password aggiornata. Accedi di nuovo; la verifica a due fattori resta attiva se configurata.'}
