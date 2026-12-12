"""Contratto worker isolato: modelli mock, fixture private e nessuna modifica del servizio."""
import argparse,base64,hashlib,importlib.util,io,json,os,stat,sys,tempfile,time,unittest
sys.dont_write_bytecode=True
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import MagicMock,patch
import numpy as np,soundfile as sf
from fastapi import HTTPException
from pydantic import ValidationError

sys.dont_write_bytecode=True
WORKER_SOURCE=Path(os.environ.get('HEALTH_VOICE_WORKER_PATH',str(Path(__file__).with_name('voice_worker.py')))).resolve()
if not WORKER_SOURCE.is_file():
 raise RuntimeError('Impostare HEALTH_VOICE_WORKER_PATH al worker da verificare, oppure copiarlo accanto al test.')
WORKER_SHA256=hashlib.sha256(WORKER_SOURCE.read_bytes()).hexdigest()

class WorkerContract(unittest.TestCase):
 def setUp(self):
  self.directory=tempfile.TemporaryDirectory(dir=Path(__file__).parent);self.addCleanup(self.directory.cleanup)
  self.base=Path(self.directory.name)
  self.assets=self.base/'assets-readonly';self.state=self.base/'state'
  self.tts=self.base/'tts-cache-readonly';self.stt=self.base/'stt-cache-readonly'
  for directory in [self.assets,self.state,self.tts,self.stt]:directory.mkdir(mode=0o700)
  self.profile=self.state/'profile.json'
  self.env=patch.dict(os.environ,{'HEALTH_VOICE_TOKEN':'synthetic-test-only',
      'HEALTH_VOICE_DIR':str(self.assets),'HEALTH_VOICE_PROFILE':str(self.profile),
      'HEALTH_TTS_CACHE':str(self.tts),'HEALTH_STT_CACHE':str(self.stt),
      'HEALTH_VOICE_INITIAL_PROFILE':'','HF_HOME':str(self.base/'qa-hf-home'),
      'NUMBA_CACHE_DIR':str(self.base/'qa-numba-cache'),'TORCH_HOME':str(self.base/'qa-torch-home'),
      'XDG_CACHE_HOME':str(self.base/'qa-xdg-cache'),'HF_HUB_OFFLINE':'1','TRANSFORMERS_OFFLINE':'1'})
  self.env.start();self.addCleanup(self.env.stop)
  self.w=self.load_worker()
  # Mantiene coerenti tutte le variabili quando una fixture cambia root.
  self.w.root=self.assets;self.w.profile_path=self.profile
  self.w.tts_cache=self.tts;self.w.stt_cache=self.stt
  self.profile.write_text('{"enabled":true}')
  self.rate=24000;self.audio=np.r_[np.zeros(12000),np.full(12000,.15),np.zeros(8000),np.full(12000,-.2),np.zeros(12000)].astype(np.float32)
  parent=self
  class Fake:
   failure=False;revoke=False;prompt_failure=False
   def generate_voice_clone(self,**kwargs):
    self.kwargs=kwargs
    if self.failure:raise RuntimeError('fake generation error')
    if self.revoke:parent.profile.write_text('{"enabled":false}')
    return [parent.audio],parent.rate
   def create_voice_clone_prompt(self,**kwargs):
    self.prompt_kwargs=kwargs
    if self.prompt_failure:raise RuntimeError('fake prompt error')
    return 'fake-prompt'
  self.fake=Fake();self.w._tts=self.fake;self.w._profile='warm-fake-profile'
 def load_worker(self):
  if hashlib.sha256(WORKER_SOURCE.read_bytes()).hexdigest()!=WORKER_SHA256:
   raise RuntimeError('Sorgente cambiata durante il collaudo: non mescolare release differenti.')
  spec=importlib.util.spec_from_file_location('worker_isolation_test',WORKER_SOURCE)
  worker=importlib.util.module_from_spec(spec);spec.loader.exec_module(worker)
  return worker
 def initial_metadata(self,enabled=True,sha=None):
  path=self.base/'initial-profile.json'
  data={'enabled':enabled,'reference_sha256':sha or self.w.EXPECTED_REFERENCE_SHA256,'synthetic':True,'marker':'initial-file'}
  path.write_text(json.dumps(data));os.environ['HEALTH_VOICE_INITIAL_PROFILE']=str(path)
  return path
 def make_readonly(self,path):
  path.chmod(0o500)
  self.addCleanup(lambda:path.chmod(0o700) if path.exists() else None)
 def speak(self):return self.w.speak(self.w.Speech(text='Prova sintetica del worker Health.'))
 def error(self,callback,code):
  with self.assertRaises(HTTPException) as caught:callback()
  self.assertEqual(caught.exception.status_code,code)
 def cold(self):
  reference=np.full(self.rate*4,.1,dtype=np.float32);path=self.w.root/self.w.REFERENCE_FILE;sf.write(path,reference,self.rate)
  self.w.EXPECTED_REFERENCE_SHA256=hashlib.sha256(path.read_bytes()).hexdigest()
  snap=self.w.tts_cache/'hub/models--Qwen--Qwen3-TTS-12Hz-1.7B-Base/snapshots'/self.w.MODEL_REVISION;snap.mkdir(parents=True)
  self.w._tts=None;self.w._profile=None
  return snap

 def cached_fixture(self):
  text='Prova sintetica del worker Health.'
  reference=np.full(self.rate*4,.1,dtype=np.float32);path=self.w.root/self.w.REFERENCE_FILE;sf.write(path,reference,self.rate)
  self.w.EXPECTED_REFERENCE_SHA256=hashlib.sha256(path.read_bytes()).hexdigest()
  manifest={'version':1,'texts':[text],'audio_sha256':{}}
  path=self.w.root/'prepared-speech.json';path.write_text(json.dumps(manifest))
  generated=self.speak();key=generated.headers['x-health-prepared-key']
  manifest['audio_sha256'][key]=hashlib.sha256(generated.body).hexdigest();path.write_text(json.dumps(manifest))
  return text,key,generated.body
 def test_32_prepared_hit_preserves_bytes_and_bypasses_busy_model(self):
  text,key,audio=self.cached_fixture();self.fake.failure=True;self.w._tts=None;self.w._profile=None
  self.w.capacity.acquire()
  try:cached=self.speak()
  finally:self.w.capacity.release()
  self.assertEqual(cached.headers['x-health-prepared'],'hit');self.assertEqual(cached.body,audio)
  directory=self.state/'prepared-audio';self.assertEqual(stat.S_IMODE(directory.stat().st_mode),0o700)
  self.assertEqual(stat.S_IMODE((directory/(key+'.wav')).stat().st_mode),0o600)
 def test_33_disabled_profile_never_delivers_prepared_audio(self):
  self.cached_fixture();self.profile.write_text('{"enabled":false}');self.error(self.speak,503)
 def test_34_corrupt_cached_audio_never_delivered(self):
  text,key,audio=self.cached_fixture();(self.state/'prepared-audio'/(key+'.wav')).write_bytes(b'corrupted')
  self.fake.failure=True
  with self.assertRaises(RuntimeError):self.speak()
 def test_35_non_allowlisted_speech_is_not_persisted(self):
  self.cached_fixture();text='Private synthetic material outside the prepared public catalog.'
  response=self.w.speak(self.w.Speech(text=text));self.assertEqual(response.headers['x-health-prepared'],'generated')
  self.assertFalse((self.state/'prepared-audio'/(self.w.prepared_key(text)+'.wav')).exists())
 def test_36_cache_invalidates_when_generation_parameters_change(self):
  self.cached_fixture();self.w.GENERATION_OPTIONS['temperature']=.96;self.fake.failure=True
  with self.assertRaises(RuntimeError):self.speak()
 def test_37_revocation_during_cached_validation_blocks_delivery(self):
  self.cached_fixture();original=self.w.prepared_audio_valid
  def validate(raw):
   valid=original(raw);self.profile.write_text('{"enabled":false}');return valid
  with patch.object(self.w,'prepared_audio_valid',validate):self.error(self.speak,503)
 def test_38_cached_file_symlink_is_not_followed(self):
  text,key,audio=self.cached_fixture();path=self.state/'prepared-audio'/(key+'.wav');path.unlink();path.symlink_to(self.w.root/'prepared-speech.json')
  self.fake.failure=True
  with self.assertRaises(RuntimeError):self.speak()
 def test_39_unindexed_checksum_is_not_a_cache_hit(self):
  text,key,audio=self.cached_fixture();(self.w.root/'prepared-speech.json').write_text(json.dumps({'version':1,'texts':[text],'audio_sha256':{}}));self.fake.failure=True
  with self.assertRaises(RuntimeError):self.speak()
 def test_40_reference_mismatch_blocks_cached_replay(self):
  self.cached_fixture();(self.w.root/self.w.REFERENCE_FILE).write_bytes(b'changed reference')
  self.error(self.speak,503)

 def test_01_token_required(self):self.error(lambda:self.w.authorized(''),401)
 def test_02_valid_token(self):self.w.authorized('Bearer synthetic-test-only')
 def test_03_capacity(self):
  self.w.capacity.acquire()
  try:self.error(self.speak,429)
  finally:self.w.capacity.release()
 def test_04_profile_disabled(self):
  self.profile.write_text('{"enabled":false}');self.error(self.speak,503)
 def test_05_revocation_during_generation(self):
  self.fake.revoke=True;self.error(self.speak,503);self.assertFalse(self.w.capacity.locked())
 def test_06_unlock_after_model_error(self):
  self.fake.failure=True
  with self.assertRaises(RuntimeError):self.speak()
  self.assertFalse(self.w.capacity.locked())
 def test_07_nonfinite(self):
  for v in [np.nan,np.inf,-np.inf]:self.error(lambda:self.w.validated_speech(np.array([v]),self.rate),503)
 def test_08_empty_or_silent(self):
  for v in [np.array([]),np.zeros(self.rate)]:self.error(lambda:self.w.validated_speech(v,self.rate),503)
 def test_09_mono_required(self):self.error(lambda:self.w.validated_speech(np.ones((3,2))*.1,self.rate),503)
 def test_10_overfullscale_rejected_not_normalized(self):
  self.error(lambda:self.w.validated_speech(np.array([1.01,-.2]),self.rate),503)
  self.assertTrue(np.array_equal(self.w.validated_speech(self.audio,self.rate),self.audio))
 def test_11_invalid_rate(self):
  for rate in [0,-1,1.5]:self.error(lambda:self.w.validated_speech(self.audio,rate),503)
 def test_12_output_integral(self):
  response=self.speak();stream=io.BytesIO();sf.write(stream,self.audio,self.rate,format='WAV')
  self.assertEqual(response.body,stream.getvalue());self.assertEqual(response.headers['cache-control'],'no-store')
 def test_13_generation_preset(self):
  self.speak();kw=self.fake.kwargs
  for k,v in {'non_streaming_mode':True,'do_sample':True,'temperature':.95,'top_p':.98,'repetition_penalty':1.05,'max_new_tokens':600,'language':'Italian'}.items():self.assertEqual(kw[k],v)
 def test_14_text_limit(self):
  self.w.Speech(text='x'*220)
  with self.assertRaises(ValidationError):self.w.Speech(text='x'*221)
 def test_15_status_and_reference_hash(self):
  s=self.w.status();self.assertEqual(s['model'],'Qwen/Qwen3-TTS-12Hz-1.7B-Base');self.assertEqual(s['naturalness_preset'],'1.7b-new');self.assertEqual(s['tempo_factor'],1.0);self.assertEqual(s['postprocessing'],'none');self.assertFalse(s['reference_matches_expected'])
  self.cold();s=self.w.status();self.assertTrue(s['reference_matches_expected']);self.assertEqual(s['reference_sha256'],self.w.EXPECTED_REFERENCE_SHA256)
 def test_16_wrong_reference_stops_before_load(self):
  from qwen_tts import Qwen3TTSModel
  self.w._tts=None;self.w._profile=None
  with patch.object(Qwen3TTSModel,'from_pretrained') as loader:self.error(self.speak,503);loader.assert_not_called()
 def test_17_pinned_offline_initialization(self):
  from qwen_tts import Qwen3TTSModel
  snapshot=self.cold()
  with patch.object(Qwen3TTSModel,'from_pretrained',return_value=self.fake) as loader:self.speak()
  self.assertEqual(loader.call_args.args[0],str(snapshot));self.assertTrue(loader.call_args.kwargs['local_files_only']);self.assertEqual(self.fake.prompt_kwargs['ref_text'],self.w.REFERENCE_TEXT);self.assertFalse(self.fake.prompt_kwargs['x_vector_only_mode']);self.assertEqual(len(self.fake.prompt_kwargs['ref_audio'][0]),self.rate*4)
 def test_18_failed_prompt_not_published(self):
  from qwen_tts import Qwen3TTSModel
  self.cold();self.fake.prompt_failure=True
  with patch.object(Qwen3TTSModel,'from_pretrained',return_value=self.fake):
   with self.assertRaises(RuntimeError):self.speak()
  self.assertIsNone(self.w._tts);self.assertIsNone(self.w._profile);self.assertFalse(self.w.capacity.locked())
 def test_19_profile_revocation_persisted(self):
  result=self.w.profile_state(self.w.ProfileState(enabled=False));self.assertFalse(result['enabled']);self.assertFalse(self.w.enabled());self.assertIn('updated_at',json.loads(self.profile.read_text()))



 def test_20_bootstrap_import_starts_disabled(self):
  self.profile.unlink();initial=self.initial_metadata(enabled=True)
  worker=self.load_worker()
  self.assertFalse(worker.enabled())
  self.assertFalse(json.loads(self.profile.read_text())['enabled'])
  self.assertTrue(json.loads(initial.read_text())['enabled'])
  self.assertEqual(stat.S_IMODE(self.profile.stat().st_mode),0o600)
  self.assertFalse((self.assets/'profile.json').exists())
 def test_21_missing_state_without_initial_fails_closed(self):
  self.profile.unlink();os.environ['HEALTH_VOICE_INITIAL_PROFILE']=''
  self.w.initialize_profile()
  self.assertFalse(self.w.enabled());self.assertFalse(self.w.status()['enabled'])
  self.error(self.speak,503)
  self.error(lambda:self.w.profile_state(self.w.ProfileState(enabled=True)),503)
  self.assertFalse(self.profile.exists())
 def test_22_corrupt_state_fails_closed(self):
  for raw in ['{broken','[]','null','true','42','{}','{"enabled":1}','{"enabled":"true"}']:
   self.profile.write_text(raw)
   self.assertFalse(self.w.enabled(),raw)
   self.error(self.speak,503)
  # JSON non leggibile/non oggetto non viene rimpiazzato implicitamente da PATCH.
  for raw in ['{broken','[]','null']:
   self.profile.write_text(raw)
   self.error(lambda:self.w.profile_state(self.w.ProfileState(enabled=True)),503)
   self.assertEqual(self.profile.read_text(),raw)
 def test_23_existing_revocation_not_overwritten(self):
  raw='{"enabled":false,"marker":"revoked"}'
  self.profile.write_text(raw);before=self.profile.stat().st_mtime_ns
  self.initial_metadata(enabled=True);self.w.initialize_profile()
  self.assertEqual(self.profile.read_text(),raw)
  self.assertEqual(self.profile.stat().st_mtime_ns,before)
  self.assertFalse(self.w.enabled())
 def test_24_existing_corruption_not_replaced_by_bootstrap(self):
  self.profile.write_text('{broken');self.initial_metadata(enabled=True)
  self.w.initialize_profile()
  self.assertEqual(self.profile.read_text(),'{broken');self.assertFalse(self.w.enabled())
 def test_25_invalid_bootstrap_metadata_cannot_create_state(self):
  self.profile.unlink();path=self.initial_metadata(sha='wrong-reference')
  with self.assertRaises(RuntimeError):self.w.initialize_profile()
  self.assertFalse(self.profile.exists())
  for raw in ['[]','null','{broken']:
   path.write_text(raw)
   with self.assertRaises((RuntimeError,ValueError)):self.w.initialize_profile()
   self.assertFalse(self.profile.exists())
 def test_26_patch_only_state_directory_and_mode600(self):
  poison=self.assets/'profile.json';poison.write_text('{"marker":"readonly-do-not-change"}')
  original=poison.read_bytes();self.profile.chmod(0o644)
  self.make_readonly(self.assets)
  result=self.w.profile_state(self.w.ProfileState(enabled=False))
  self.assertFalse(result['enabled']);self.assertEqual(poison.read_bytes(),original)
  self.assertEqual(stat.S_IMODE(self.profile.stat().st_mode),0o600)
  self.assertEqual(list(self.state.glob('profile-*.json')),[])
  self.assertFalse(self.w.enabled())
 def test_27_stt_uses_separate_cache_offline_mock(self):
  self.w._stt=None;self.make_readonly(self.stt)
  samples=np.arange(16000,dtype=np.int16)
  part=SimpleNamespace(to_ndarray=lambda:samples[None,:])
  resampler=SimpleNamespace(resample=lambda frame:[part])
  class Container:
   def __enter__(self):return self
   def __exit__(self,*args):return False
   def decode(self,**kwargs):return iter([object()])
  model=MagicMock();model.transcribe.return_value=([SimpleNamespace(text='Trascrizione sintetica QA')],None)
  constructor=MagicMock(return_value=model)
  with patch.object(self.w.av,'open',return_value=Container()),patch.object(self.w.av,'AudioResampler',return_value=resampler),patch.dict(sys.modules,{'faster_whisper':SimpleNamespace(WhisperModel=constructor)}):
   result=self.w.transcribe(self.w.Audio(content_base64=base64.b64encode(b'synthetic-qa-audio').decode()))
  self.assertEqual(result['text'],'Trascrizione sintetica QA')
  kwargs=constructor.call_args.kwargs
  self.assertTrue(kwargs['local_files_only'])
  self.assertEqual(kwargs['download_root'],str(self.stt))
  self.assertEqual(kwargs['revision'],'536b0662742c02347bc0e980a01041f333bce120')
  self.assertEqual(model.transcribe.call_args.args[0].dtype,np.float32)
  self.assertEqual(list(self.stt.iterdir()),[])
  self.assertFalse(self.w.capacity.locked())
 def test_28_missing_or_unreadable_profile_read_is_closed(self):
  self.profile.unlink();self.assertIsNone(self.w.read_profile());self.assertFalse(self.w.enabled())
  with patch.object(type(self.profile),'read_text',side_effect=OSError('synthetic permission denied')):
   self.assertIsNone(self.w.read_profile());self.assertFalse(self.w.enabled())
 def test_29_bootstrap_exclusive_creation_preserves_concurrent_revocation(self):
  self.profile.unlink();self.initial_metadata(enabled=True)
  real_open=os.open
  def concurrent_open(path,flags,mode):
   self.profile.write_text('{"enabled":false,"marker":"concurrent-revocation"}')
   raise FileExistsError('synthetic concurrent creation')
  with patch.object(self.w.os,'open',side_effect=concurrent_open):self.w.initialize_profile()
  self.assertFalse(self.w.enabled())
  self.assertEqual(json.loads(self.profile.read_text())['marker'],'concurrent-revocation')


 def test_30_revocation_inside_wav_encoder_blocks_response(self):
  real_write=self.w.sf.write
  def revoke_inside_encoder(*args,**kwargs):
   result=real_write(*args,**kwargs)
   self.profile.write_text('{"enabled":false,"marker":"revoked-during-encoding"}')
   return result
  with patch.object(self.w.sf,'write',side_effect=revoke_inside_encoder):self.error(self.speak,503)
  self.assertFalse(self.w.capacity.locked())
  self.assertFalse(self.w.enabled())
 def test_31_durable_state_order_and_fsync_failure_no_ack(self):
  events=[];real_temporary=self.w.tempfile.NamedTemporaryFile;real_replace=self.w.os.replace
  class TracedStream:
   def __init__(self,stream):self.stream=stream
   def __getattr__(self,name):return getattr(self.stream,name)
   def flush(self):events.append('flush');return self.stream.flush()
   def __enter__(self):self.stream.__enter__();return self
   def __exit__(self,*args):return self.stream.__exit__(*args)
  def temporary(*args,**kwargs):return TracedStream(real_temporary(*args,**kwargs))
  def fsync(fd):events.append('fsync_dir' if stat.S_ISDIR(os.fstat(fd).st_mode) else 'fsync_file')
  def replace(*args,**kwargs):events.append('replace');return real_replace(*args,**kwargs)
  def update():
   result=self.w.profile_state(self.w.ProfileState(enabled=False))
   events.append('ack');return result
  with patch.object(self.w.tempfile,'NamedTemporaryFile',side_effect=temporary),patch.object(self.w.os,'fsync',side_effect=fsync),patch.object(self.w.os,'replace',side_effect=replace):
   result=update()
  self.assertFalse(result['enabled'])
  self.assertLess(events.index('flush'),events.index('fsync_file'))
  self.assertLess(events.index('fsync_file'),events.index('replace'))
  self.assertLess(events.index('replace'),events.index('fsync_dir'))
  self.assertLess(events.index('fsync_dir'),events.index('ack'))
  for failing_kind in ['fsync_file','fsync_dir']:
   with self.subTest(fsync_failure=failing_kind):
    self.profile.write_text('{"enabled":true}');events.clear()
    def failure(fd):
     kind='fsync_dir' if stat.S_ISDIR(os.fstat(fd).st_mode) else 'fsync_file'
     events.append(kind)
     if kind==failing_kind:raise OSError('synthetic fsync failure')
    with patch.object(self.w.os,'fsync',side_effect=failure):
     with self.assertRaises((OSError,HTTPException)):update()
    self.assertNotIn('ack',events)
    if failing_kind=='fsync_file':self.assertTrue(self.w.enabled())
    else:self.assertFalse(self.w.enabled())

if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--report',type=Path,default=Path(__file__).with_name('isolation-contract-verifica.json'))
 options=parser.parse_args()
 suite=unittest.defaultTestLoader.loadTestsFromTestCase(WorkerContract)
 started=time.monotonic();result=unittest.TextTestRunner(verbosity=2).run(suite)
 report={'date':'2026-11-12','tests_run':result.testsRun,'passed':result.testsRun-len(result.failures)-len(result.errors),'failures':len(result.failures),'errors':len(result.errors),'duration_seconds':round(time.monotonic()-started,3),'worker_source':str(WORKER_SOURCE),'worker_sha256':WORKER_SHA256,'harness_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'real_inference':False,'live_state_changed':False,'mode':'modelli mock e fixture private; non prova di permessi systemd o uso reale cache readonly','details':[{'test':str(test),'traceback':trace} for test,trace in result.failures+result.errors]}
 options.report.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
 raise SystemExit(0 if result.wasSuccessful() else 1)
