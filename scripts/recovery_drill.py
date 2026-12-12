"""Health logical recovery drill: consistent Data Pump snapshot, locked disposable schema, content comparison."""
from pathlib import Path
from datetime import datetime,date,timezone
from decimal import Decimal
import os,sys,json,subprocess,shlex,re,hashlib,time,secrets,base64
import oracledb
from dotenv import load_dotenv
ROOT=Path(__file__).resolve().parents[1]
STAGE=None
PRIVATE=None
SSH=['ssh','-i',str(Path.home()/'.ssh/rowtech_root_ed25519'),'-o','IdentitiesOnly=yes','-o','BatchMode=yes','root@neltharion.rowtech.it']
CONTAINER=['podman','exec','-i','--user','oracle','-e','ORACLE_PDB_SID=FREEPDB1','health-oracle']
def remote(args,input=None,include_stderr=False):
 p=subprocess.run(SSH+[shlex.join(args)],input=input,text=True,capture_output=True)
 if p.returncode:raise RuntimeError('Remote operation failed: '+p.stdout[-1000:]+p.stderr[-1000:])
 return (p.stdout+('\n'+p.stderr if include_stderr else '')).strip()
def sql(text):
 return remote(CONTAINER+['sqlplus','-s','/ as sysdba'],'whenever sqlerror exit sql.sqlcode\nset pagesize 0 heading off feedback off linesize 500\n'+text+'\nexit\n')
def ident(value):
 if not re.fullmatch(r'[A-Z][A-Z0-9_]{0,127}',value):raise ValueError('Invalid identifier')
 return value

def canonical(value):
 if value is None:return ['null']
 if isinstance(value,oracledb.LOB):value=value.read()
 if isinstance(value,bytes):return ['bytes',base64.b64encode(value).decode()]
 if isinstance(value,(datetime,date)):return [type(value).__name__,value.isoformat()]
 if isinstance(value,dict):
  if any(not isinstance(k,str) for k in value):raise TypeError('Non-string JSON key')
  return ['object',[[k,canonical(value[k])] for k in sorted(value)]]
 if isinstance(value,list):return ['array',[canonical(v) for v in value]]
 if isinstance(value,bool):return ['bool',value]
 if isinstance(value,str):return ['str',value]
 if isinstance(value,Decimal):return ['decimal',str(value)]
 if isinstance(value,int):return ['int',str(value)]
 if isinstance(value,float):return ['float',value.hex()]
 raise TypeError('Unrecognized Oracle value type: '+type(value).__name__)

def fingerprints(connection,owner,tables,scn=None):
 result={}
 with connection.cursor() as c:
  c.arraysize=500
  for table in tables:
   c.execute('SELECT column_name,data_type FROM dba_tab_columns WHERE owner=:owner AND table_name=:table_name ORDER BY column_id',owner=owner,table_name=table)
   metadata=c.fetchall();columns=[ident(name) for name,kind in metadata]
   # TO_CLOB preserves full text while removing the IS JSON auto-decoding metadata.
   # This avoids one network roundtrip per JSON document and compares exact stored text.
   projection=','.join(('TO_CLOB('+ident(name)+')' if kind=='CLOB' else ident(name)) for name,kind in metadata)
   c.execute(f'SELECT {projection} FROM {ident(owner)}.{ident(table)}'+(' AS OF SCN '+str(int(scn)) if scn else ''),fetch_lobs=False,fetch_decimals=True)
   hashes=[]
   for row in c:
    hashes.append(hashlib.sha256(json.dumps([canonical(v) for v in row],ensure_ascii=False,separators=(',',':')).encode()).digest())
    if len(hashes)>1000000:raise RuntimeError('Recovery drill row budget exceeded')
   digest=hashlib.sha256(json.dumps(columns).encode())
   for h in sorted(hashes):digest.update(h)
   result[table]={'rows':len(hashes),'sha256':digest.hexdigest()}
   print('Verified table fingerprint:',owner+'.'+table,len(hashes),'rows',flush=True)
 return result

def save_private(name,value):
 p=PRIVATE/name;p.write_text(json.dumps(value,indent=2)+'\n');p.chmod(0o600)

def main():
 global STAGE,PRIVATE
 import argparse
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--state-dir',type=Path,required=True,help='Nuova directory privata esterna alla cartella distribuita')
 args=parser.parse_args();STAGE=args.state_dir.expanduser().resolve()
 STAGE.mkdir(mode=0o700,parents=True,exist_ok=True);STAGE.chmod(0o700)
 PRIVATE=STAGE/'private'
 if PRIVATE.is_symlink():raise RuntimeError('Private state must not be a symlink')
 PRIVATE.mkdir(mode=0o700,exist_ok=True);PRIVATE.chmod(0o700)
 if (PRIVATE/'run-state.json').exists():raise RuntimeError('Use a new state directory; a previous run exists')
 load_dotenv(ROOT/'.env')
 suffix=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')+'_'+secrets.token_hex(3).upper()
 schema='HBR_'+secrets.token_hex(8).upper();directory='HBD_'+secrets.token_hex(6).upper()
 assert re.fullmatch(r'HBR_[0-9A-F]{16}',schema) and re.fullmatch(r'HBD_[0-9A-F]{12}',directory)
 path='/opt/oracle/oradata/health-backup-'+suffix
 report={'started_utc':datetime.now(timezone.utc).isoformat(),'restore_schema':schema,'directory':directory,'container_path':path,'live_database_overwritten':False,'content_comparison':False,'cleanup_complete':False}
 save_private('run-state.json',report)
 system=oracledb.connect(user='system',password=os.environ['ORACLE_SYSTEM_PASSWORD'],dsn=os.environ['ORACLE_DSN']);system.call_timeout=20000
 made_schema=False;made_directory=False
 start=time.monotonic()
 try:
  with system.cursor() as c:
   c.execute('SELECT COUNT(*) FROM dba_users WHERE username=:name',name=schema);assert c.fetchone()[0]==0
   c.execute('SELECT COUNT(*) FROM dba_directories WHERE directory_name=:name',name=directory);assert c.fetchone()[0]==0
   c.execute("SELECT COUNT(*) FROM dba_scheduler_jobs WHERE owner='HEALTH'");assert c.fetchone()[0]==0,'Jobs require separate isolated restore environment'
   c.execute("SELECT COUNT(*) FROM dba_jobs WHERE schema_user='HEALTH'");assert c.fetchone()[0]==0
   c.execute("SELECT COUNT(*) FROM dba_triggers WHERE owner='HEALTH' AND base_object_type<>'TABLE'");assert c.fetchone()[0]==0
   c.execute("SELECT COUNT(*) FROM dba_db_links WHERE owner='HEALTH'");assert c.fetchone()[0]==0
   c.execute("SELECT table_name FROM dba_tables WHERE owner='HEALTH' ORDER BY table_name");tables=[ident(r[0]) for r in c]
   c.execute("SELECT COUNT(*) FROM dba_objects WHERE owner='HEALTH' AND status='INVALID'");assert c.fetchone()[0]==0
  remote(CONTAINER+['mkdir','-m','700',path])
  sql(f"CREATE DIRECTORY {directory} AS '{path}';");made_directory=True
  scn=sql('SELECT current_scn FROM v$database;');assert re.fullmatch(r'\d+',scn)
  report['scn']=scn;report['table_count']=len(tables);save_private('run-state.json',report)
  snapshot=fingerprints(system,'HEALTH',tables,scn);save_private('snapshot-content.json',snapshot)
  print('Snapshot captured:',len(tables),'tables; data kept private.',flush=True)
  t=time.monotonic();command=CONTAINER+['expdp','USERID="/ as sysdba"','SCHEMAS=HEALTH','DIRECTORY='+directory,'DUMPFILE=health.dmp','LOGFILE=export.log','FLASHBACK_SCN='+scn,'LOGTIME=ALL','METRICS=YES']
  log=remote(command,include_stderr=True);p=PRIVATE/'export.log';p.write_text(log);p.chmod(0o600);report['export_seconds']=round(time.monotonic()-t,3)
  if re.search(r'ORA-\d+',log):raise RuntimeError('Export reports Oracle errors; see private log')
  print('Export complete:',report['export_seconds'],'s',flush=True)
  sql(f'CREATE USER {schema} NO AUTHENTICATION ACCOUNT LOCK;\nALTER USER {schema} QUOTA 1G ON USERS;');made_schema=True
  save_private('run-state.json',report)
  t=time.monotonic();command=CONTAINER+['impdp','USERID="/ as sysdba"','DIRECTORY='+directory,'DUMPFILE=health.dmp','LOGFILE=restore.log','REMAP_SCHEMA=HEALTH:'+schema,'EXCLUDE=USER,GRANT,SYSTEM_GRANT,ROLE_GRANT,DEFAULT_ROLE','LOGTIME=ALL','METRICS=YES']
  log=remote(command,include_stderr=True);p=PRIVATE/'restore.log';p.write_text(log);p.chmod(0o600);report['import_seconds']=round(time.monotonic()-t,3)
  if re.search(r'ORA-\d+',log):raise RuntimeError('Restore reports Oracle errors; see private log')
  print('Import complete:',report['import_seconds'],'s',flush=True)
  sql(f"BEGIN DBMS_UTILITY.COMPILE_SCHEMA(schema=>'{schema}',compile_all=>FALSE); END;\n/")
  restored=fingerprints(system,schema,tables);save_private('restored-content.json',restored)
  assert snapshot==restored,'Content mismatch'
  report['content_comparison']=True;report['row_count']=sum(i['rows'] for i in snapshot.values())
  with system.cursor() as c:
   c.execute('SELECT object_name,object_type FROM dba_objects WHERE owner=:owner AND status=\'INVALID\'',owner=schema);report['invalid_objects']=[list(r) for r in c];assert not report['invalid_objects']
   c.execute('SELECT COUNT(*) FROM dba_tab_privs WHERE owner=:owner',owner=schema);report['object_grants']=c.fetchone()[0];assert report['object_grants']==0
   c.execute('SELECT COUNT(*) FROM dba_sys_privs WHERE grantee=:owner',owner=schema);assert c.fetchone()[0]==0
   c.execute('SELECT COUNT(*) FROM dba_role_privs WHERE grantee=:owner',owner=schema);assert c.fetchone()[0]==0
   c.execute('SELECT authentication_type,account_status FROM dba_users WHERE username=:owner',owner=schema);auth,status=c.fetchone();assert auth=='NONE' and 'LOCKED' in status
   report['restore_authentication']=auth;report['restore_status']=status
   c.execute("SELECT name,type,referenced_owner,referenced_name FROM dba_dependencies WHERE owner=:owner AND referenced_owner='HEALTH'",owner=schema);report['live_schema_dependencies']=[list(r) for r in c];assert not report['live_schema_dependencies']
  report['verification_seconds']=round(time.monotonic()-start,3);print('Content fingerprints, privileges, lock and dependencies verified.',flush=True)
 finally:
  errors=[]
  if made_schema:
   try:sql('DROP USER '+schema+' CASCADE;')
   except Exception as e:errors.append('restore schema: '+type(e).__name__)
  if made_directory:
   try:sql('DROP DIRECTORY '+directory+';')
   except Exception as e:errors.append('directory: '+type(e).__name__)
  try:system.close()
  except Exception as e:errors.append('connection close: '+type(e).__name__)
  report['cleanup_complete']=not errors;report['cleanup_errors']=errors;report['elapsed_seconds']=round(time.monotonic()-start,3);save_private('run-state.json',report)
  if errors:raise RuntimeError('Restore drill cleanup incomplete; see private state')
 STAGE.joinpath('restore-verifica.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report),flush=True)
if __name__=='__main__':main()
