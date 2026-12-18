"""Gestione personale di TOTP, recupero e sessioni. Nessuna consegna email automatica."""
import base64
import io
import json

import pyotp
import qrcode
import qrcode.image.svg
from fastapi import APIRouter,HTTPException,Request,Response
from pydantic import BaseModel,Field

from .mfa_security import get_mfa,new_recovery_codes,staff_mfa_required,verify_second_factor,verify_totp
from .router import Account,COOKIE,issue_session
from .security import cipher,digest,limiter,password_hash,password_matches
from .store import audit,query,transaction

router=APIRouter(prefix='/api/portal',tags=['Protezione account'])


class Credentials(BaseModel):
    password: str=Field(min_length=1,max_length=128)
    code: str|None=Field(default=None,max_length=40)


class FactorCode(BaseModel):
    code: str=Field(min_length=6,max_length=40)


class PasswordChange(BaseModel):
    password: str=Field(min_length=1,max_length=128)
    new_password: str=Field(min_length=12,max_length=128)
    code: str|None=Field(default=None,max_length=40)


def locked_account(cursor,account_id):
    rows=query(cursor,'SELECT id,email,password_hash,role,disabled FROM hp_account WHERE id=:id FOR UPDATE',{'id':account_id})
    if not rows or rows[0]['disabled']:
        raise HTTPException(401,'Account non disponibile')
    return rows[0]


def reauthenticate(cursor,account_id,password):
    row=locked_account(cursor,account_id)
    if not password_matches(password,row['password_hash']):
        raise HTTPException(401,'Password non valida')
    return row


def current_token(request):
    return digest(request.cookies.get(COOKIE,''))


def retain_current_session(cursor,account_id,request,level):
    token=current_token(request)
    cursor.execute('DELETE FROM hp_session WHERE account_id=:id AND token_hash<>:token',dict(id=account_id,token=token))
    cursor.execute('UPDATE hp_session SET factor_level=:factor_level WHERE account_id=:id AND token_hash=:token',
                   dict(id=account_id,token=token,factor_level=level))


@router.get('/mfa')
def mfa_status(account: Account):
    with transaction() as cursor:
        row=get_mfa(cursor,account['id'])
    return {'enabled':bool(row and row['enabled']),'pending':bool(row and not row['enabled']),
            'recovery_remaining':len(row['recovery_hashes']) if row and row['enabled'] else 0,
            'required_for_role':staff_mfa_required(account['role']), 'session_factor_level':account['factor_level']}


@router.post('/mfa/enroll')
def enroll(body: Credentials,request: Request,account: Account):
    limiter.check('mfa-enroll:'+account['id'],6,3600)
    secret=pyotp.random_base32()
    with transaction() as cursor:
        row=reauthenticate(cursor,account['id'],body.password)
        existing=get_mfa(cursor,account['id'])
        if existing and existing['enabled']:
            verify_second_factor(cursor,account['id'],body.code,required=True)
        encrypted=cipher().encrypt(secret.encode()).decode()
        cursor.execute('''MERGE INTO hp_mfa m USING(SELECT :id account_id FROM dual) s ON(m.account_id=s.account_id)
            WHEN MATCHED THEN UPDATE SET secret_cipher=:secret_cipher,enabled=0,last_counter=NULL,
                 recovery_hashes='[]',updated_at=SYS_EXTRACT_UTC(SYSTIMESTAMP)
            WHEN NOT MATCHED THEN INSERT(account_id,secret_cipher,enabled,recovery_hashes)
                 VALUES(s.account_id,:secret_cipher,0,'[]')''',dict(id=account['id'],secret_cipher=encrypted))
        retain_current_session(cursor,account['id'],request,1)
        audit(cursor,account['id'],'mfa.enroll',account['id'])
    uri=pyotp.TOTP(secret).provisioning_uri(name=row['email'],issuer_name='Atlante del farmaco')
    image=qrcode.make(uri,image_factory=qrcode.image.svg.SvgPathImage,box_size=6,border=4)
    stream=io.BytesIO();image.save(stream)
    return {'secret':secret,'uri':uri,'qr_data_url':'data:image/svg+xml;base64,'+base64.b64encode(stream.getvalue()).decode(),
            'next':'Scansiona il QR o inserisci il codice segreto nel tuo autenticatore, poi conferma con un codice a sei cifre. Le altre sessioni sono state revocate.'}


@router.post('/mfa/enable')
def enable(body: FactorCode,request: Request,account: Account):
    limiter.check('mfa-enable:'+account['id'],12,3600)
    with transaction() as cursor:
        locked_account(cursor,account['id'])
        row=get_mfa(cursor,account['id'],True)
        if not row or row['enabled']:
            raise HTTPException(409,'Avvia prima la configurazione di un autenticatore')
        secret=cipher().decrypt(row['secret_cipher'].encode()).decode()
        counter=verify_totp(secret,body.code,row['last_counter'])
        if counter is None:
            raise HTTPException(401,'Codice non valido. Controlla l’orario del dispositivo.')
        codes,hashes=new_recovery_codes(account['id'])
        cursor.execute('UPDATE hp_mfa SET enabled=1,last_counter=:counter,recovery_hashes=:hashes,updated_at=SYS_EXTRACT_UTC(SYSTIMESTAMP) WHERE account_id=:id',
                       dict(id=account['id'],counter=counter,hashes=hashes))
        retain_current_session(cursor,account['id'],request,2)
        audit(cursor,account['id'],'mfa.enable',account['id'])
    return {'enabled':True,'recovery_codes':codes,'notice':'Conserva questi codici privatamente: ogni codice funziona una sola volta e non sarà mostrato di nuovo.'}


@router.post('/mfa/disable')
def disable(body: Credentials,request: Request,account: Account):
    if staff_mfa_required(account['role']):
        raise HTTPException(403,'Il tuo ruolo richiede due fattori. Puoi sostituire l’autenticatore mantenendo la verifica.')
    limiter.check('mfa-disable:'+account['id'],6,3600)
    with transaction() as cursor:
        reauthenticate(cursor,account['id'],body.password)
        verify_second_factor(cursor,account['id'],body.code,required=True)
        cursor.execute('DELETE FROM hp_mfa WHERE account_id=:id',{'id':account['id']})
        retain_current_session(cursor,account['id'],request,1)
        audit(cursor,account['id'],'mfa.disable',account['id'])
    return {'enabled':False}


@router.post('/password')
def change_password(body: PasswordChange,request: Request,response: Response,account: Account):
    limiter.check('password:'+account['id'],6,3600)
    encoded=password_hash(body.new_password)
    with transaction() as cursor:
        row=reauthenticate(cursor,account['id'],body.password)
        if password_matches(body.new_password,row['password_hash']):
            raise HTTPException(422,'Scegli una password diversa da quella attuale')
        factor=verify_second_factor(cursor,account['id'],body.code)
        cursor.execute('UPDATE hp_account SET password_hash=:password_hash WHERE id=:id',dict(id=account['id'],password_hash=encoded))
        cursor.execute('UPDATE hp_reset SET used_at=SYS_EXTRACT_UTC(SYSTIMESTAMP) WHERE account_id=:id AND used_at IS NULL',{'id':account['id']})
        cursor.execute('DELETE FROM hp_session WHERE account_id=:id',{'id':account['id']})
        csrf=issue_session(cursor,account['id'],response,factor_level=2 if factor else 1)
        audit(cursor,account['id'],'password.change',account['id'])
    return {'status':'ok','csrf':csrf,'other_sessions_revoked':True}


@router.get('/sessions')
def sessions(request: Request,account: Account):
    with transaction() as cursor:
        return query(cursor,'''SELECT created_at,expires_at,CASE WHEN token_hash=:token THEN 1 ELSE 0 END current_session,
            factor_level FROM hp_session WHERE account_id=:id AND expires_at>SYS_EXTRACT_UTC(SYSTIMESTAMP) ORDER BY created_at DESC''',
            dict(id=account['id'],token=current_token(request)))


@router.post('/sessions/revoke-others')
def revoke_others(request: Request,account: Account):
    with transaction() as cursor:
        locked_account(cursor,account['id'])
        cursor.execute('DELETE FROM hp_session WHERE account_id=:id AND token_hash<>:token',dict(id=account['id'],token=current_token(request)))
        count=cursor.rowcount
        audit(cursor,account['id'],'session.revoke_others',account['id'],str(count))
    return {'revoked':count}
