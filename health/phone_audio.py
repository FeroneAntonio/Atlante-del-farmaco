"""Private, expiring playback for prepared prompts and public query answers."""
import hashlib
import hmac
import json
import os
import re
import threading
import time
from collections import OrderedDict
from urllib.error import URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from health.config import ROOT

MAX_AUDIO = 480_000
PLAY_SECONDS = 150
CACHE_SIZE = 24
audio_cache = OrderedDict()
cache_lock = threading.Lock()
render_slots = threading.BoundedSemaphore(2)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def voice_id():
    value = os.getenv('HEALTH_ELEVEN_VOICE_ID', '')
    return value if re.fullmatch(r'[A-Za-z0-9_-]{10,40}', value) else ''


def digest_for(text):
    return hashlib.sha256(text.encode()).hexdigest()


def read_audio(voice, digest):
    with cache_lock:
        audio = audio_cache.get((voice, digest))
        if audio:
            audio_cache.move_to_end((voice, digest))
            return audio
    path = ROOT / 'phone-audio' / voice / (digest + '.ulaw')
    try:
        with path.open('rb') as clip:
            audio = clip.read(MAX_AUDIO+1)
    except OSError:
        return None
    return audio if 800 <= len(audio) <= MAX_AUDIO else None


def signature(token, voice, digest, expires):
    body = f'health-phone-audio:{voice}:{digest}:{expires}'.encode()
    return hmac.new(token.encode(), body, 'sha256').hexdigest()


def playback_url(text):
    voice = voice_id()
    token = os.getenv('TWILIO_AUTH_TOKEN', '')
    origin = os.getenv('HEALTH_PUBLIC_ORIGIN', '')
    if not (voice and token and origin.startswith('https://') and os.getenv('HEALTH_INBOUND_PHONE') == '1'):
        return None
    digest = digest_for(text)
    if not read_audio(voice, digest):
        return None
    expires = int(time.time())+PLAY_SECONDS
    mac = signature(token, voice, digest, expires)
    return f'{origin}/api/phone/audio/{digest}?expires={expires}&sig={mac}'


def authorized_audio(digest, expires, mac):
    voice = voice_id()
    token = os.getenv('TWILIO_AUTH_TOKEN', '')
    if not (os.getenv('HEALTH_INBOUND_PHONE') == '1' and voice and token
            and re.fullmatch(r'[0-9a-f]{64}', digest) and re.fullmatch(r'[0-9a-f]{64}', mac)):
        return None
    now = int(time.time())
    if not now <= expires <= now+PLAY_SECONDS or not hmac.compare_digest(signature(token, voice, digest, expires), mac):
        return None
    return read_audio(voice, digest)


def prepare_answer(text):
    """Synthesize only the public answer supplied by the caller of this function."""
    voice = voice_id()
    key = os.getenv('HEALTH_ELEVEN_API_KEY', '')
    if not (voice and key and 1 <= len(text) <= 480):
        return
    digest = digest_for(text)
    if read_audio(voice, digest) or not render_slots.acquire(blocking=False):
        return
    try:
        request = Request(
            f'https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=ulaw_8000',
            data=json.dumps({'text': text, 'language_code': 'it', 'model_id': 'eleven_flash_v2_5',
                             'voice_settings': {'stability': 0.55, 'similarity_boost': 0.75, 'speed': 1.0}}).encode(),
            headers={'xi-api-key': key, 'Content-Type': 'application/json'}, method='POST')
        try:
            with build_opener(NoRedirect()).open(request, timeout=2.2) as reply:
                if not reply.headers.get('Content-Type', '').startswith('audio/'):
                    return
                audio = reply.read(MAX_AUDIO+1)
        except (URLError, OSError):
            return
        if 800 <= len(audio) <= MAX_AUDIO:
            with cache_lock:
                audio_cache[(voice, digest)] = audio
                audio_cache.move_to_end((voice, digest))
                if len(audio_cache) > CACHE_SIZE:
                    audio_cache.popitem(last=False)
    finally:
        render_slots.release()
