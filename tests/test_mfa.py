"""Controlli puri su anti-replay e limiti del verificatore TOTP."""
from types import SimpleNamespace
import pyotp
from health.portal import mfa_security

SECRET='GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ'


def test_known_totp_vector_and_replay(monkeypatch):
    monkeypatch.setattr(mfa_security,'time',SimpleNamespace(time=lambda:59))
    assert pyotp.TOTP(SECRET).at(59)=='287082'
    assert mfa_security.verify_totp(SECRET,'287082')==1
    assert mfa_security.verify_totp(SECRET,'287082',last_counter=1) is None


def test_unicode_digits_and_invalid_codes_are_rejected(monkeypatch):
    monkeypatch.setattr(mfa_security,'time',SimpleNamespace(time=lambda:59))
    for code in ('２８７０８２','٢٨٧٠٨٢','abcdef','12345','1234567'):
        assert mfa_security.verify_totp(SECRET,code) is None


def test_recovery_codes_are_random_hashed_and_account_bound():
    codes,encoded=mfa_security.new_recovery_codes('account-a')
    assert len(codes)==len(set(codes))==10
    assert all(len(code)==24 for code in codes)
    assert all(code not in encoded for code in codes)
    assert mfa_security.digest('account-a:'+codes[0]) in encoded
    assert mfa_security.digest('account-b:'+codes[0]) not in encoded
