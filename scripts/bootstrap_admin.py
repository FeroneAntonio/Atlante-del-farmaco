#!/usr/bin/env python3
"""Crea il primo invito amministratore; non crea password né disattiva MFA."""
import argparse,json,secrets,sys,os
from datetime import datetime,timedelta,timezone
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from health.config import Settings
from health.portal.security import normalized_email,digest
import oracledb

def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--email',required=True);parser.add_argument('--output',type=Path,required=True)
 args=parser.parse_args();email=normalized_email(args.email)
 # O_EXCL evita la sovrascrittura di un invito già consegnato.
 fd=os.open(args.output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 settings=Settings.from_env(owner=True);token=secrets.token_urlsafe(32)
 try:
  with oracledb.connect(user=settings.user,password=settings.password,dsn=settings.dsn) as conn:
   cur=conn.cursor();cur.execute("LOCK TABLE hp_account IN EXCLUSIVE MODE WAIT 5")
   cur.execute("SELECT COUNT(*) FROM hp_account WHERE role='admin' AND disabled=0")
   if cur.fetchone()[0]:raise RuntimeError('Esiste già un amministratore attivo: usare il suo flusso inviti.')
   cur.execute("SELECT COUNT(*) FROM hp_invite WHERE role='admin' AND used_at IS NULL AND expires_at>SYS_EXTRACT_UTC(SYSTIMESTAMP)")
   if cur.fetchone()[0]:raise RuntimeError('Esiste già un invito amministratore valido: recuperarlo privatamente.')
   expires=datetime.now(timezone.utc).replace(tzinfo=None)+timedelta(hours=48)
   cur.execute("INSERT INTO hp_invite(token_hash,email,role,expires_at) VALUES(:token,:email,'admin',:expires)",dict(token=digest(token),email=email,expires=expires))
   payload=dict(email=email,invite=token,expires_at=expires.isoformat()+'Z',url='https://health.rowtech.it/workspace.html#personal',instructions='Registrati con questa email e una tua password, oppure accedi e riscatta l’invito in Protezione. Configura poi il tuo autenticatore. Il secondo fattore è obbligatorio per le funzioni amministrative.')
   with os.fdopen(fd,'w') as stream:json.dump(payload,stream,ensure_ascii=False,indent=2);stream.flush();os.fsync(stream.fileno())
   conn.commit()
 except BaseException:
  try:os.close(fd)
  except OSError:pass
  args.output.unlink(missing_ok=True)
  raise
 print('Invito creato e conservato nel file privato richiesto. Nessuna credenziale mostrata.')

if __name__=='__main__':main()
