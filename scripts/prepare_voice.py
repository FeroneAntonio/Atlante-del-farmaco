"""Prepara le risposte pubbliche allowlistate nel worker privato Health. Eseguire sul server come utente del sito."""
from pathlib import Path
import http.client,socket,json,time,hashlib,os,tempfile
from dotenv import dotenv_values
root=Path('/var/www/clients/client1/web117/private')
config=dotenv_values(root/'app/.env');token=config['HEALTH_VOICE_TOKEN']
class Connection(http.client.HTTPConnection):
 def connect(self):
  self.sock=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);self.sock.settimeout(180);self.sock.connect('/run/health-voice-api.sock')
def request(path,payload=None):
 conn=Connection('localhost',timeout=180);start=time.monotonic()
 try:
  conn.request('POST' if payload is not None else 'GET',path,body=json.dumps(payload).encode() if payload is not None else None,headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
  r=conn.getresponse();raw=r.read(4*1024*1024+1)
  if r.status!=200:raise RuntimeError('Voice HTTP '+str(r.status))
  assert len(raw)<=4*1024*1024
  return raw,dict(r.getheaders()),round((time.monotonic()-start)*1000,3)
 finally:conn.close()
raw,_,_=request('/status');status=json.loads(raw)
assert status['enabled'] is True,'Voice disabled: consent is not changed'
manifest_path=root/'voice-isolated/code/prepared-speech.json';manifest=json.loads(manifest_path.read_text())
results=[];checksums={}
for item in manifest['prompts']:
 raw,headers,elapsed=request('/speak',{'text':item['text']})
 assert raw[:4]==b'RIFF' and headers['x-health-prepared'] in ('generated','hit')
 key=headers['x-health-prepared-key'];assert len(key)==64
 checksums[key]=hashlib.sha256(raw).hexdigest()
 results.append({'question':item['question'],'first_request_ms':elapsed,'first_request_mode':headers['x-health-prepared'],'bytes':len(raw),'key':key,'sha256':checksums[key]})
 print(json.dumps(results[-1],ensure_ascii=False),flush=True)
manifest['audio_sha256']=checksums
with tempfile.NamedTemporaryFile(dir=manifest_path.parent,delete=False,mode='w') as f:
 json.dump(manifest,f,ensure_ascii=False,indent=2);f.write('\n');f.flush();os.fsync(f.fileno());tmp=Path(f.name)
tmp.chmod(0o644);tmp.replace(manifest_path)
for item,result in zip(manifest['prompts'],results):
 raw,headers,elapsed=request('/speak',{'text':item['text']})
 assert headers['x-health-prepared']=='hit' and hashlib.sha256(raw).hexdigest()==result['sha256']
 result['cached_ms']=elapsed
 print(json.dumps({'question':item['question'],'cached_ms':elapsed,'byte_identical':True},ensure_ascii=False),flush=True)
raw,_,_=request('/status');status=json.loads(raw);assert status['enabled'] is True and status['prepared_available']==len(manifest['texts'])
report={'items':results,'status':status,'consent_unchanged':True,'cache_bounded_bytes':16*4*1024*1024}
report_path=root/'voice-isolated/qa/prepared-live.json';report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');report_path.chmod(0o600)
print('REPORT '+json.dumps(report,ensure_ascii=False),flush=True)
