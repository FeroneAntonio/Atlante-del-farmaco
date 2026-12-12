"""Worker locale CPU, autenticato soltanto dall'API Health. Usare il servizio isolato con identità distinta dall'API."""
import base64
import hashlib
import io
import json
import logging
import os
import secrets
import stat
import re
import threading
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import av
import numpy as np
import soundfile as sf
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
root=Path(os.environ.get('HEALTH_VOICE_DIR','/var/www/clients/client1/web117/private/voice'))
profile_path=Path(os.environ.get('HEALTH_VOICE_PROFILE',str(root/'profile.json')))
tts_cache=Path(os.environ.get('HEALTH_TTS_CACHE',str(root/'hf-cache')))
stt_cache=Path(os.environ.get('HEALTH_STT_CACHE',str(root/'models')))
capacity=threading.Lock()
profile_lock=threading.Lock()
_tts=None
_stt=None
_profile=None
MODEL_REPO='Qwen/Qwen3-TTS-12Hz-1.7B-Base'
MODEL_REVISION='fd4b254389122332181a7c3db7f27e918eec64e3'
REFERENCE_FILE='reference-user-confirmed.wav'
EXPECTED_REFERENCE_SHA256='d8a92b8d13ec9977ad1be25ea0a39ac3c17df72b979e5d63d1a857dab330a177'
# L’utente ha confermato la voce del riferimento e scelto questa base come più vicina.
# La trascrizione resta di lavoro: non è una certificazione di identità o somiglianza.
REFERENCE_TEXT="Sono il professore Francesco Bonavolontà dell'Università degli Studi di Napoli Federico Secondo."
NATURALNESS_PRESET='1.7b-new'


# Only explicitly prepared public responses are persisted; arbitrary speech stays uncached.
PREPARED_SCHEMA=1
PREPARED_MAX_ITEMS=16
PREPARED_MAX_AUDIO=4*1024*1024
prepared_lock=threading.Lock()
prepared_stats={'hits':0,'misses':0,'writes':0}
GENERATION_OPTIONS={'max_new_tokens':600,'non_streaming_mode':True,'do_sample':True,'temperature':.95,'top_p':.98,'repetition_penalty':1.05}
VOICE_SEED=2026
VOICE_LANGUAGE='Italian'


def prepared_texts():
    try:
        with (root/'prepared-speech.json').open('rb') as stream:raw=stream.read(32769)
        if len(raw)>32768:return frozenset()
        value=json.loads(raw)
        texts=value['texts']
        if value.get('version')!=1 or not isinstance(texts,list) or not 1<=len(texts)<=PREPARED_MAX_ITEMS:return frozenset()
        if any(not isinstance(text,str) or not 1<=len(text)<=220 for text in texts):return frozenset()
        return frozenset(texts)
    except (OSError,ValueError,TypeError,KeyError):return frozenset()


def prepared_checksum(text):
    try:
        with (root/'prepared-speech.json').open('rb') as stream:raw=stream.read(32769)
        if len(raw)>32768:return None
        data=json.loads(raw);hashes=data.get('audio_sha256',{})
        if not isinstance(hashes,dict) or len(hashes)>PREPARED_MAX_ITEMS:return None
        digest=hashes.get(prepared_key(text))
        return digest if isinstance(digest,str) and re.fullmatch(r'[a-f0-9]{64}',digest) else None
    except (OSError,ValueError,TypeError):return None


def prepared_key(text):
    data={'schema':PREPARED_SCHEMA,'model':MODEL_REPO,'revision':MODEL_REVISION,'reference':EXPECTED_REFERENCE_SHA256,
          'reference_text':REFERENCE_TEXT,'preset':NATURALNESS_PRESET,'language':VOICE_LANGUAGE,'seed':VOICE_SEED,'options':GENERATION_OPTIONS,'text':text}
    return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()


def prepared_directory():
    directory=profile_path.parent/'prepared-audio'
    try:
        directory.mkdir(mode=0o700,exist_ok=True)
        status=directory.lstat()
        if not stat.S_ISDIR(status.st_mode) or stat.S_IMODE(status.st_mode)&0o077 or status.st_uid!=os.getuid():return None
        return directory
    except OSError:return None


def prepared_audio_valid(raw):
    if len(raw)>PREPARED_MAX_AUDIO or len(raw)<44 or raw[:4]!=b'RIFF' or raw[8:12]!=b'WAVE':return False
    if int.from_bytes(raw[4:8],'little')+8!=len(raw):return False
    try:
        info=sf.info(io.BytesIO(raw))
        return info.format=='WAV' and info.subtype=='PCM_16' and info.channels==1 and 0<info.duration<=60
    except (ValueError,RuntimeError):return False


def read_prepared(text,count_hit=True):
    if text not in prepared_texts():return None
    expected=prepared_checksum(text)
    if expected is None:return None
    if reference_digest()!=EXPECTED_REFERENCE_SHA256:
        raise HTTPException(503,'Riferimento vocale non corrispondente alla versione verificata')
    with prepared_lock:
        directory=prepared_directory()
        if directory is None:return None
        try:
            descriptor=os.open(directory/(prepared_key(text)+'.wav'),os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
            with os.fdopen(descriptor,'rb') as stream:
                status=os.fstat(stream.fileno())
                if not stat.S_ISREG(status.st_mode) or status.st_size>PREPARED_MAX_AUDIO:return None
                raw=stream.read(PREPARED_MAX_AUDIO+1)
            if hashlib.sha256(raw).hexdigest()!=expected or not prepared_audio_valid(raw):return None
            if count_hit:prepared_stats['hits']+=1
            return raw
        except OSError:
            if count_hit:prepared_stats['misses']+=1
            return None


def store_prepared(text,raw):
    texts=prepared_texts()
    if text not in texts or not prepared_audio_valid(raw):return
    with prepared_lock:
        directory=prepared_directory()
        if directory is None:return
        temporary=None
        try:
            valid={prepared_key(value)+'.wav' for value in texts}
            # This private directory contains only regenerable prepared audio.
            for path in directory.iterdir():
                if (re.fullmatch(r'[a-f0-9]{64}\.wav',path.name) and path.name not in valid) or path.name.startswith('prepared-'):
                    path.unlink(missing_ok=True)
            with tempfile.NamedTemporaryFile(dir=directory,prefix='prepared-',suffix='.tmp',delete=False) as stream:
                temporary=Path(stream.name);os.chmod(stream.name,0o600);stream.write(raw);stream.flush();os.fsync(stream.fileno())
            os.replace(temporary,directory/(prepared_key(text)+'.wav'))
            descriptor=os.open(directory,os.O_RDONLY|os.O_DIRECTORY)
            try:os.fsync(descriptor)
            finally:os.close(descriptor)
            prepared_stats['writes']+=1
        except OSError:
            logging.getLogger(__name__).warning('Audio preparato non archiviato; nessun testo registrato')
        finally:
            if temporary is not None:
                try:temporary.unlink(missing_ok=True)
                except OSError:logging.getLogger(__name__).warning('Temporaneo audio da riconciliare')


def prepared_count():
    try:
        return sum(read_prepared(text,count_hit=False) is not None for text in prepared_texts())
    except HTTPException:
        return 0


def reference_digest():
    path=root/REFERENCE_FILE
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validated_speech(audio,rate):
    """Restituisce l’output integrale valido; non corregge tempo, frequenza o ampiezza."""
    values=np.asarray(audio,dtype=np.float32)
    if values.ndim!=1 or not len(values) or not np.isfinite(values).all() or not isinstance(rate,(int,np.integer)) or rate<=0:
        raise HTTPException(503,'Audio sintetico non disponibile. Puoi continuare in modalità testo.')
    peak=float(np.abs(values).max())
    if peak<=0 or peak>1:
        raise HTTPException(503,'Audio sintetico non valido. Puoi continuare in modalità testo.')
    return values


def authorized(authorization: str=Header(default='')):
    token=os.environ.get('HEALTH_VOICE_TOKEN','')
    if not token or not secrets.compare_digest(authorization,'Bearer '+token):
        raise HTTPException(401,'Accesso non consentito')


def initialize_profile():
    """Uno stato mancante viene ricreato disabilitato, mai riattivato implicitamente."""
    initial=os.environ.get('HEALTH_VOICE_INITIAL_PROFILE')
    if not initial or profile_path.exists():return
    data=json.loads(Path(initial).read_text())
    if not isinstance(data,dict) or data.get('reference_sha256')!=EXPECTED_REFERENCE_SHA256:
        raise RuntimeError('Metadati iniziali del profilo non validi')
    data['enabled']=False
    data['updated_at']=datetime.now(timezone.utc).isoformat()
    profile_path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    try:
        descriptor=os.open(profile_path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    except FileExistsError:return
    with os.fdopen(descriptor,'w') as stream:
        json.dump(data,stream,ensure_ascii=False,indent=2)
        stream.flush();os.fsync(stream.fileno())
    directory=os.open(profile_path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(directory)
    finally:os.close(directory)


def read_profile():
    try:
        data=json.loads(profile_path.read_text())
        return data if isinstance(data,dict) else None
    except (OSError,ValueError):return None


def enabled():
    data=read_profile()
    return data is not None and data.get('enabled') is True


initialize_profile()


class Speech(BaseModel):
    text: str=Field(min_length=1,max_length=220)


@app.post('/speak',dependencies=[Depends(authorized)])
def speak(body: Speech):
    global _tts,_profile
    if not enabled():
        raise HTTPException(503,'Profilo vocale disattivato')
    cached=read_prepared(body.text)
    if cached is not None:
        if not enabled():raise HTTPException(503,'Profilo vocale disattivato')
        return Response(cached,media_type='audio/wav',headers={'Cache-Control':'no-store','X-Health-Prepared':'hit','X-Health-Prepared-Key':prepared_key(body.text)})
    if not capacity.acquire(blocking=False):
        raise HTTPException(429,'Worker occupato')
    try:
        import torch
        if _tts is None or _profile is None:
            from qwen_tts import Qwen3TTSModel
            if reference_digest()!=EXPECTED_REFERENCE_SHA256:
                raise HTTPException(503,'Riferimento vocale non disponibile o non corrispondente alla versione verificata')
            snapshot=tts_cache/'hub/models--Qwen--Qwen3-TTS-12Hz-1.7B-Base/snapshots'/MODEL_REVISION
            if not snapshot.is_dir():
                raise HTTPException(503,'Modello vocale locale non disponibile')
            audio,rate=sf.read(root/REFERENCE_FILE,dtype='float32')
            if audio.ndim!=1 or len(audio)<int(rate*3) or not np.isfinite(audio).all():
                raise HTTPException(503,'Riferimento vocale non valido')
            torch.set_num_threads(4)
            model=Qwen3TTSModel.from_pretrained(str(snapshot),device_map='cpu',dtype=torch.float32,attn_implementation='sdpa',local_files_only=True)
            prompt=model.create_voice_clone_prompt(ref_audio=(audio,rate),ref_text=REFERENCE_TEXT,x_vector_only_mode=False)
            # Nessuno stato parziale se caricamento o costruzione del prompt falliscono.
            _tts,_profile=model,prompt
        # Lo stesso seed del benchmark approvato come base; il lock esclude generazioni concorrenti.
        torch.manual_seed(VOICE_SEED)
        samples,rate=_tts.generate_voice_clone(text=body.text,language=VOICE_LANGUAGE,voice_clone_prompt=_profile,**GENERATION_OPTIONS)
        if not enabled():
            raise HTTPException(503,'Profilo vocale disattivato')
        if not samples:
            raise HTTPException(503,'Audio sintetico non disponibile')
        rendered=validated_speech(samples[0],rate)
        if not enabled():
            raise HTTPException(503,'Profilo vocale disattivato')
        stream=io.BytesIO();sf.write(stream,rendered,rate,format='WAV')
        if not enabled():
            raise HTTPException(503,'Profilo vocale disattivato')
        raw=stream.getvalue()
        store_prepared(body.text,raw)
        if not enabled():raise HTTPException(503,'Profilo vocale disattivato')
        return Response(raw,media_type='audio/wav',headers={'Cache-Control':'no-store','X-Health-Prepared':'generated','X-Health-Prepared-Key':prepared_key(body.text) if body.text in prepared_texts() else ''})
    finally:
        capacity.release()


class Audio(BaseModel):
    content_base64: str=Field(max_length=4_000_000)


@app.post('/transcribe',dependencies=[Depends(authorized)])
def transcribe(body: Audio):
    global _stt
    if not capacity.acquire(blocking=False):
        raise HTTPException(429,'Worker occupato')
    try:
        try:
            raw=base64.b64decode(body.content_base64,validate=True)
            if len(raw)>3_000_000:
                raise ValueError()
            chunks=[];length=0
            resampler=av.AudioResampler(format='s16',layout='mono',rate=16000)
            with av.open(io.BytesIO(raw)) as container:
                for frame in container.decode(audio=0):
                    for part in resampler.resample(frame):
                        values=part.to_ndarray().flatten();length+=len(values);chunks.append(values)
                    if length>16000*45:
                        raise ValueError('Audio oltre 45 secondi')
            if not chunks:
                raise ValueError()
            audio=np.concatenate(chunks).astype(np.float32)/32768
        except Exception:
            raise HTTPException(422,'Audio non valido o oltre 45 secondi') from None
        if _stt is None:
            from faster_whisper import WhisperModel
            _stt=WhisperModel('small',device='cpu',compute_type='int8',cpu_threads=4,download_root=str(stt_cache),revision='536b0662742c02347bc0e980a01041f333bce120',local_files_only=True)
        segments,_=_stt.transcribe(audio,language='it',vad_filter=True)
        text=' '.join(segment.text.strip() for segment in segments)
        return {'text':text,'provider':'faster-whisper locale','editable':True}
    finally:
        capacity.release()


@app.get('/status',dependencies=[Depends(authorized)])
def status():
    digest=reference_digest()
    return {'prepared_items':len(prepared_texts()),'prepared_available':prepared_count(),'prepared_stats':dict(prepared_stats),'enabled':enabled(),'synthetic':True,'tts_loaded':_tts is not None,'stt_loaded':_stt is not None,'model':MODEL_REPO,'revision':MODEL_REVISION,'prompt_mode':'icl','naturalness_preset':NATURALNESS_PRESET,'tempo_factor':1.0,'postprocessing':'none','internal_pauses_modified':False,'reference_sha256':digest,'reference_matches_expected':digest==EXPECTED_REFERENCE_SHA256,'reference_voice_user_confirmed':True,'reference_transcript_verified':False}


class ProfileState(BaseModel):
    enabled: bool


@app.patch('/profile',dependencies=[Depends(authorized)])
def profile_state(body: ProfileState):
    path=profile_path
    with profile_lock:
        data=read_profile()
        if data is None:
            raise HTTPException(503,'Profilo non disponibile o non leggibile')
        data['enabled']=body.enabled
        data['updated_at']=datetime.now(timezone.utc).isoformat()
        temporary=None
        try:
            with tempfile.NamedTemporaryFile(mode='w',dir=path.parent,prefix='profile-',suffix='.json',delete=False) as stream:
                temporary=Path(stream.name)
                os.chmod(stream.name,0o600)
                json.dump(data,stream,ensure_ascii=False,indent=2)
                stream.flush();os.fsync(stream.fileno())
            os.replace(temporary,path)
            directory=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
            try:os.fsync(directory)
            finally:os.close(directory)
        finally:
            if temporary is not None:
                try:temporary.unlink(missing_ok=True)
                except OSError:logging.getLogger(__name__).warning('File temporaneo del profilo da riconciliare')
    return {'enabled':body.enabled,'synthetic':True,'effect':'Nuove sintesi abilitate' if body.enabled else 'Nuove sintesi bloccate; file già scaricati non revocabili'}
