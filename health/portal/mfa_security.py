"""TOTP con anti-replay e recupero monouso. Il segreto è cifrato, non esposto nelle letture."""
import hmac
import json
import os
import secrets
import time

import pyotp
from fastapi import HTTPException
from .security import cipher,digest
from .store import query,json_value

PRIVILEGED_ROLES=('admin','reviewer','clinician','director')


def staff_mfa_required(role):
    return os.getenv('HEALTH_REQUIRE_STAFF_MFA')=='1' and role in PRIVILEGED_ROLES


def normalize_code(value):
    return (value or '').strip().replace(' ','').replace('-','').lower()


def verify_totp(secret,code,last_counter=None):
    code=normalize_code(code)
    if len(code)!=6 or not code.isascii() or not code.isdigit():
        return None
    counter=int(time.time())//30
    totp=pyotp.TOTP(secret)
    for offset in (-1,0,1):
        candidate=counter+offset
        if last_counter is not None and candidate<=last_counter:
            continue
        if hmac.compare_digest(totp.at(candidate*30),code):
            return candidate
    return None


def get_mfa(cursor,account_id,lock=False):
    rows=query(cursor,'SELECT * FROM hp_mfa WHERE account_id=:id'+(' FOR UPDATE' if lock else ''),{'id':account_id})
    if not rows: return None
    row=rows[0]
    hashes=json_value(row['recovery_hashes'])
    if not isinstance(hashes,list) or not all(isinstance(item,str) for item in hashes):
        raise HTTPException(503,'Configurazione dei recuperi non disponibile')
    row['recovery_hashes']=hashes
    return row


def verify_second_factor(cursor,account_id,code,*,required=False):
    row=get_mfa(cursor,account_id,True)
    if not row or not row['enabled']:
        if required:
            raise HTTPException(403,'Attiva l’autenticazione a due fattori nella sezione Protezione')
        return False
    if not code:
        raise HTTPException(422,'Inserisci il codice dell’autenticatore o un codice di recupero')
    secret=cipher().decrypt(row['secret_cipher'].encode()).decode()
    counter=verify_totp(secret,code,row['last_counter'])
    if counter is not None:
        cursor.execute('UPDATE hp_mfa SET last_counter=:counter,updated_at=SYS_EXTRACT_UTC(SYSTIMESTAMP) WHERE account_id=:id',dict(counter=counter,id=account_id))
        return True
    recovery=list(row['recovery_hashes'])
    target=digest(account_id+':'+normalize_code(code))
    matched=next((value for value in recovery if hmac.compare_digest(value,target)),None)
    if matched:
        recovery.remove(matched)
        cursor.execute('UPDATE hp_mfa SET recovery_hashes=:hashes,updated_at=SYS_EXTRACT_UTC(SYSTIMESTAMP) WHERE account_id=:id',dict(hashes=json.dumps(recovery),id=account_id))
        return True
    raise HTTPException(401,'Codice non valido o già utilizzato. Attendi il prossimo codice oppure usa un codice di recupero.')


def new_recovery_codes(account_id):
    codes=[secrets.token_hex(12) for _ in range(10)]
    return codes,json.dumps([digest(account_id+':'+code) for code in codes])
