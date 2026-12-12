"""La voce usa solo ticket firmati e ruoli espliciti; nessun modello scaricato nei test."""
import base64
import json
import time
from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from health import voice


def test_unsigned_and_expired_tickets_never_reach_worker(monkeypatch):
    monkeypatch.setenv('HEALTH_VOICE_TOKEN','qa-private-token-for-test')
    worker=Mock();monkeypatch.setattr(voice,'worker',worker)
    ticket=voice.speech_ticket('Riepilogo pubblico')
    payload,signature=ticket.rsplit('.',1)
    tampered=base64.urlsafe_b64encode(json.dumps({'text':'Altro testo','expires':int(time.time())+60}).encode()).decode()+'.'+signature
    from types import SimpleNamespace
    real_clock=voice.time
    monkeypatch.setattr(voice,'time',SimpleNamespace(time=lambda:0))
    expired=voice.speech_ticket('Riepilogo scaduto')
    monkeypatch.setattr(voice,'time',real_clock)
    for value in (tampered,'invalid',expired):
        with pytest.raises(HTTPException) as error:voice.speak(voice.Speak(ticket=value),{'id':'qa-ticket'})
        assert error.value.status_code==422
    worker.assert_not_called()


def test_profile_requires_admin(monkeypatch):
    worker=Mock();monkeypatch.setattr(voice,'worker',worker)
    with pytest.raises(HTTPException) as error:voice.profile_state({'id':'qa','role':'member'})
    assert error.value.status_code==403
    worker.assert_not_called()


def test_transcription_bad_worker_json_is_recoverable(monkeypatch):
    monkeypatch.setattr(voice,'worker',lambda *args,**kwargs:b'{invalid')
    with pytest.raises(HTTPException) as error:voice.transcribe(voice.Recording(content_base64='YQ=='),{'id':'qa-stt'})
    assert error.value.status_code==503


def test_spoken_decimal_preserves_zero_and_never_changes_displayed_answer():
    original='Spesa nel periodo circa 1,06 miliardi di euro.'
    assert voice.spoken_summary(original)=='Spesa nel periodo circa uno virgola zero sei miliardi di euro.'
    assert original=='Spesa nel periodo circa 1,06 miliardi di euro.'


def test_spoken_summary_ends_at_complete_sentence_or_word():
    assert voice.spoken_summary('Prima frase completa. '+('Dettaglio lungo ' *30))=='Prima frase completa.'
    summary=voice.spoken_summary('Confronta '+('autorizzazioni ' *30))
    assert len(summary)<=220 and summary.endswith('autorizzazioni.')


@pytest.mark.parametrize('raw',[b'{invalid',b'[]',b'{"enabled":"true","synthetic":true}',b'{"enabled":true}'])
def test_invalid_worker_profile_is_recoverable_before_audit(monkeypatch,raw):
    monkeypatch.setattr(voice,'worker',lambda *args,**kwargs:raw)
    account={'id':'qa-profile','role':'admin','factor_level':2}
    for operation in (lambda:voice.profile_state(account),lambda:voice.set_profile_state(voice.ProfileState(enabled=False),account)):
        with pytest.raises(HTTPException) as error:operation()
        assert error.value.status_code==503


def test_valid_worker_profile_preserves_explicit_disabled_state():
    assert voice.profile_json(b'{"enabled":false,"synthetic":true}')['enabled'] is False


def test_worker_auth_key_cannot_forge_production_speech_ticket(monkeypatch):
    import hashlib,hmac
    monkeypatch.setenv('APP_ENV','production')
    auth_key='worker-auth-'+('a'*40);signing_key='api-only-'+('b'*40)
    monkeypatch.setenv('HEALTH_VOICE_TOKEN',auth_key);monkeypatch.setenv('HEALTH_SPEECH_SIGNING_KEY',signing_key)
    target=Mock(return_value=b'RIFF synthetic test only');monkeypatch.setattr(voice,'worker',target)
    ticket=voice.speech_ticket('Risposta pubblica sintetica')
    payload,_=ticket.rsplit('.',1)
    forged=payload+'.'+hmac.new(auth_key.encode(),payload.encode(),hashlib.sha256).hexdigest()
    with pytest.raises(HTTPException) as error:voice.speak(voice.Speak(ticket=forged),{'id':'qa-ticket-separate-keys'})
    assert error.value.status_code==422;target.assert_not_called()
    assert voice.speak(voice.Speak(ticket=ticket),{'id':'qa-ticket-separate-keys'}).body.startswith(b'RIFF')
    target.assert_called_once()


def test_production_missing_signing_key_disables_voice_ticket(monkeypatch):
    monkeypatch.setenv('APP_ENV','production');monkeypatch.setenv('HEALTH_VOICE_TOKEN','worker-only-'+('a'*40))
    monkeypatch.delenv('HEALTH_SPEECH_SIGNING_KEY',raising=False)
    assert voice.speech_ticket('Risposta pubblica') is None
    with pytest.raises(HTTPException) as error:voice.speak(voice.Speak(ticket='invalid'),{'id':'qa-ticket-no-signing'})
    assert error.value.status_code==503


def test_expired_ticket_does_not_consume_synthesis_quota(monkeypatch):
    from types import SimpleNamespace
    monkeypatch.setenv('HEALTH_VOICE_TOKEN','qa-private-token')
    monkeypatch.setenv('HEALTH_SPEECH_SIGNING_KEY','qa-signing-secret-'+'x'*32)
    original_clock=voice.time
    monkeypatch.setattr(voice,'time',SimpleNamespace(time=lambda:0))
    ticket=voice.speech_ticket('Risposta pubblica scaduta')
    monkeypatch.setattr(voice,'time',original_clock)
    key='tts:qa-expired-no-quota'
    voice.limiter._events.pop(key,None)
    worker=Mock();monkeypatch.setattr(voice,'worker',worker)
    with pytest.raises(HTTPException) as error:
        voice.speak(voice.Speak(ticket=ticket),{'id':'qa-expired-no-quota'})
    assert error.value.status_code==422 and not voice.limiter._events.get(key)
    worker.assert_not_called()


def test_fresh_speech_uses_bounded_timeout_below_proxy(monkeypatch):
    monkeypatch.setenv('HEALTH_VOICE_TOKEN','qa-private-token')
    monkeypatch.setenv('HEALTH_SPEECH_SIGNING_KEY','qa-signing-secret-'+'x'*32)
    worker=Mock(return_value=b'RIFF synthetic');monkeypatch.setattr(voice,'worker',worker)
    voice.limiter._events.pop('tts:qa-voice-timeout',None)
    voice.speak(voice.Speak(ticket=voice.speech_ticket('Risposta pubblica')),{'id':'qa-voice-timeout'})
    worker.assert_called_once_with('/speak',{'text':'Risposta pubblica'},timeout=160)


def test_hourly_limit_is_explicit_and_prevents_generation(monkeypatch):
    monkeypatch.setenv('HEALTH_VOICE_TOKEN','qa-private-token')
    monkeypatch.setenv('HEALTH_SPEECH_SIGNING_KEY','qa-signing-secret-'+'x'*32)
    account={'id':'qa-voice-limit'};key='tts:'+account['id'];voice.limiter._events.pop(key,None)
    for _ in range(6):voice.limiter.check(key,6,3600)
    worker=Mock();monkeypatch.setattr(voice,'worker',worker)
    try:
        with pytest.raises(HTTPException) as error:
            voice.speak(voice.Speak(ticket=voice.speech_ticket('Risposta pubblica')),account)
        assert error.value.status_code==429 and 'Limite orario' in error.value.detail
        worker.assert_not_called()
    finally:voice.limiter._events.pop(key,None)
