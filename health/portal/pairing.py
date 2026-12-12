"""Controllo dell’account destinatario prima di concedere una delega."""
import secrets
from datetime import datetime,timedelta,timezone
from fastapi import HTTPException
from .security import digest,limiter,normalized_email
from .store import transaction,lock_account,query,audit,uid


def issue_pairing(account):
    limiter.check('pairing-issue:'+account['id'],10,3600)
    token=secrets.token_urlsafe(32)
    expires=datetime.now(timezone.utc)+timedelta(minutes=15)
    with transaction() as cursor:
        lock_account(cursor,account['id'])
        cursor.execute('DELETE FROM hp_pairing WHERE account_id=:actor AND used_at IS NULL',{'actor':account['id']})
        cursor.execute('INSERT INTO hp_pairing(token_hash,account_id,expires_at) VALUES(:token,:actor,:expires)',
                       dict(token=digest(token),actor=account['id'],expires=expires.replace(tzinfo=None)))
        audit(cursor,account['id'],'pairing.create',account['id'])
    return {'code':token,'expires_at':expires.isoformat(),'expires_in_minutes':15,
            'delivery':'Condividi privatamente questo codice con la persona che vuole delegarti. Non viene inviata alcuna email.'}


def cancel_pairing(account):
    with transaction() as cursor:
        lock_account(cursor,account['id'])
        cursor.execute('DELETE FROM hp_pairing WHERE account_id=:actor AND used_at IS NULL',{'actor':account['id']})
        audit(cursor,account['id'],'pairing.cancel',account['id'])
    return {'status':'ok'}


def create_paired_delegation(body,account):
    if not account['patient_code']:
        raise HTTPException(403,'La delega richiede un profilo paziente verificato')
    limiter.check('pairing-redeem:'+account['id'],10,900)
    token=digest(body.recipient_code)
    unavailable='Codice o destinatario non disponibile. Chiedi un nuovo codice direttamente alla persona.'
    with transaction() as cursor:
        recipients=query(cursor,'''SELECT p.account_id FROM hp_pairing p JOIN hp_account a ON a.id=p.account_id
            WHERE p.token_hash=:token AND a.email=:email AND a.disabled=0
            AND p.used_at IS NULL AND p.expires_at>SYS_EXTRACT_UTC(SYSTIMESTAMP)''',
            dict(token=token,email=normalized_email(body.email)))
        if not recipients or recipients[0]['account_id']==account['id']:
            raise HTTPException(422,unavailable)
        recipient=recipients[0]['account_id']
        # Ordine comune per evitare deadlock tra deleghe incrociate.
        for actor in sorted((account['id'],recipient)):lock_account(cursor,actor)
        current=query(cursor,'''SELECT account_id FROM hp_pairing WHERE token_hash=:token
            AND account_id=:actor AND used_at IS NULL AND expires_at>SYS_EXTRACT_UTC(SYSTIMESTAMP) FOR UPDATE''',
            dict(token=token,actor=recipient))
        if not current:raise HTTPException(422,unavailable)
        count=query(cursor,'''SELECT COUNT(*) n FROM hp_delegation WHERE owner_id=:owner AND pairing_hash IS NOT NULL
            AND revoked_at IS NULL AND expires_at>SYS_EXTRACT_UTC(SYSTIMESTAMP)''',{'owner':account['id']})[0]['n']
        if count>=20:raise HTTPException(409,'Limite di venti deleghe attive raggiunto. Revoca quelle non più necessarie.')
        cursor.execute('''UPDATE hp_pairing SET used_at=SYS_EXTRACT_UTC(SYSTIMESTAMP)
            WHERE token_hash=:token AND used_at IS NULL AND expires_at>SYS_EXTRACT_UTC(SYSTIMESTAMP)''',{'token':token})
        if cursor.rowcount!=1:raise HTTPException(422,unavailable)
        item_id=uid()
        cursor.execute('''INSERT INTO hp_delegation(id,owner_id,delegate_id,expires_at,pairing_hash)
            VALUES(:id,:owner,:delegate,SYS_EXTRACT_UTC(SYSTIMESTAMP)+NUMTODSINTERVAL(:days,'DAY'),:token)''',
            dict(id=item_id,owner=account['id'],delegate=recipient,days=body.days,token=token))
        audit(cursor,account['id'],'delegation.create',item_id,'recipient_account_control_confirmed')
        audit(cursor,recipient,'pairing.redeem',item_id)
    return {'id':item_id,'recipient_confirmed':True}
