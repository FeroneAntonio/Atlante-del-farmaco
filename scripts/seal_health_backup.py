"""Seal a verified Health restore snapshot and current runtime; keys remain separate."""
from pathlib import Path
import json,subprocess,shlex,re
import argparse
parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--state-dir',type=Path,required=True)
STAGE=parser.parse_args().state_dir.expanduser().resolve()
state=json.loads((STAGE/'restore-verifica.json').read_text())
assert state['content_comparison'] and state['cleanup_complete'] and not state['invalid_objects'] and not state['live_schema_dependencies']
container_path=state['container_path'];suffix=container_path.rsplit('health-backup-',1)[1]
assert re.fullmatch(r'\d{8}T\d{6}_[A-F0-9]{6}',suffix)
code=r'''
from pathlib import Path
import subprocess,os,json,hashlib,stat,tarfile,io
root=Path('/var/lib/rowtech-health');site=Path('/var/www/clients/client1/web117/private');suffix=SUFFIX
backup=root/'backups'/suffix
backup.mkdir(mode=0o700,parents=True,exist_ok=False)
key=root/'backup-passphrase'
assert key.is_file() and stat.S_IMODE(key.stat().st_mode)==0o600
home=root/'gnupg';assert home.is_dir()
gpg=['gpg','--homedir',str(home),'--batch','--pinentry-mode','loopback','--passphrase-file',str(key)]
source=root/'oradata'/('health-backup-'+suffix)/'health.dmp'
assert source.is_file()
def digest(path):
 with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
sealed=backup/'health.dmp.gpg'
subprocess.run(gpg+['--symmetric','--cipher-algo','AES256','--output',str(sealed),str(source)],check=True,capture_output=True);sealed.chmod(0o600)
process=subprocess.Popen(gpg+['--decrypt',str(sealed)],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
try:
 actual=hashlib.file_digest(process.stdout,'sha256').hexdigest()
finally:process.stdout.close()
assert process.wait()==0 and actual==digest(source)
units=['health-api.service','health-voice-isolated.service','health-voice-isolated.socket','health-pdf.service','health-pdf.socket','health-source.service','health-source.socket','container-health-oracle.service','container-health-llm-private.service','container-health-llm-gateway.service']
unitdir=backup/'units';unitdir.mkdir(mode=0o700)
for unit in units:
 raw=subprocess.run(['systemctl','cat',unit],check=True,capture_output=True).stdout
 p=unitdir/unit;p.write_bytes(raw);p.chmod(0o600)
fixture=backup/'fixtures';fixture.mkdir(mode=0o700)
fixture_code="from pathlib import Path;from dotenv import dotenv_values;from cryptography.fernet import Fernet;import hashlib,sys;key=dotenv_values('/var/www/clients/client1/web117/private/app/.env')['HEALTH_ENCRYPTION_KEY'];raw=b'%PDF-1.4\\nHealth recovery probe: synthetic, no patient data.\\n';p=Path(sys.argv[1])/'key-check.enc';p.write_bytes(Fernet(key.encode()).encrypt(raw));p.chmod(0o600);print(hashlib.sha256(raw).hexdigest())"
fixture_sha=subprocess.run([str(site/'app/.venv/bin/python'),'-c',fixture_code,str(fixture)],check=True,capture_output=True,text=True).stdout.strip()
for label,environment in [('api',site/'app/.venv'),('media',site/'media-tools')]:
 raw=subprocess.run([str(environment/'bin/python'),'-c',"import importlib.metadata as m,json;print(json.dumps(sorted((d.metadata['Name'],d.version) for d in m.distributions())))"],check=True,capture_output=True).stdout
 p=unitdir/(label+'-packages.json');p.write_bytes(raw);p.chmod(0o600)
# Only Health files. Models and virtualenvs are reproducible dependencies, not copied.
paths=[root/'oracle.env',unitdir,fixture,site/'app/.env',site/'app/health',site/'app/scripts',site/'app/sql',site/'app/pyproject.toml',site/'app/requirements.lock',site/'app/data',site/'app/docs',site/'clinical',site/'voice-isolated/worker.env',site/'voice-isolated/code',site/'llm-gateway/code',site/'source-worker/code',site/'pdf-worker',Path('/var/lib/health-voice-isolated/profile.json')]
assert all(p.exists() for p in paths)
archive=backup/'health-runtime.tar.gpg'
args=['tar','--one-file-system','--exclude=__pycache__','--exclude=*.pyc','--exclude=._*','-cf','-','-C','/']+[str(p).lstrip('/') for p in paths]
tar=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
try:result=subprocess.run(gpg+['--symmetric','--cipher-algo','AES256','--output',str(archive)],stdin=tar.stdout,capture_output=True)
finally:tar.stdout.close()
error=tar.stderr.read();rc=tar.wait()
if rc or result.returncode:raise RuntimeError('Runtime archive failed')
archive.chmod(0o600)
# Stream-decrypt and read every regular file, without extracting plaintext on disk.
process=subprocess.Popen(gpg+['--decrypt',str(archive)],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
entries={}
try:
 with tarfile.open(fileobj=process.stdout,mode='r|') as opened:
  for member in opened:
   if member.isdir():continue
   if not member.isfile() or member.name.startswith('/') or '..' in Path(member.name).parts:raise RuntimeError('Unexpected archive entry')
   content=opened.extractfile(member);entries[member.name]={'bytes':member.size,'sha256':hashlib.file_digest(content,'sha256').hexdigest()}
finally:process.stdout.close()
assert process.wait()==0
for path in paths:
 if path.is_file():assert entries[str(path).lstrip('/')]['sha256']==digest(path)
assert not any(name.endswith('backup-passphrase') for name in entries)
manifest={'scn':SCN,'dump_bytes':source.stat().st_size,'dump_plain_sha256':digest(source),'dump_encrypted_bytes':sealed.stat().st_size,'dump_encrypted_sha256':digest(sealed),'runtime_encrypted_bytes':archive.stat().st_size,'runtime_encrypted_sha256':digest(archive),'runtime_files':len(entries),'dump_decryption_verified':True,'runtime_stream_decryption_verified':True,'key_in_backup':False,'encrypted_backup_path':str(backup),'units':units,'key_fixture_plain_sha256':fixture_sha}
p=backup/'runtime-manifest.private.json';p.write_text(json.dumps(entries,indent=2)+'\n');p.chmod(0o600)
p=backup/'manifest.json';p.write_text(json.dumps(manifest,indent=2)+'\n');p.chmod(0o600)
print(json.dumps(manifest),flush=True)
'''.replace('SUFFIX',repr(suffix)).replace('SCN',repr(state['scn']))
r=subprocess.run(['ssh','-i',str(Path.home()/'.ssh/rowtech_root_ed25519'),'-o','BatchMode=yes','root@neltharion.rowtech.it','python3 -c '+shlex.quote(code)],capture_output=True,text=True)
if r.returncode:raise RuntimeError(r.stderr[-2500:])
report=json.loads(r.stdout);(STAGE/'encryption-verifica.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report),flush=True)
