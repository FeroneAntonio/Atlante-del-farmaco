import hashlib
import json
from pathlib import Path
from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from health.portal import sources
from health.unix_http import UnixHTTPStatus


@pytest.fixture
def curated(tmp_path,monkeypatch):
    monkeypatch.setattr(sources,'ROOT',tmp_path)
    base=tmp_path/'data/materiali';base.mkdir(parents=True)
    (tmp_path/'docs').mkdir()
    raw=b'%PDF-synthetic';(base/'source.pdf').write_bytes(raw)
    digest=hashlib.sha256(raw).hexdigest()
    (tmp_path/'docs/source-manifest.json').write_text(json.dumps({'files':{'source.pdf':{'bytes':len(raw),'sha256':digest}}}))
    return base,raw,digest


def test_source_requires_manifest_and_rejects_changed_bytes(curated):
    base,raw,digest=curated
    assert sources.source_bytes('source.pdf')==(raw,digest)
    (base/'source.pdf').write_bytes(b'%PDF-tampered!')
    with pytest.raises(HTTPException) as error:sources.source_bytes('source.pdf')
    assert error.value.status_code==409
    (base/'unlisted.pdf').write_bytes(raw)
    with pytest.raises(HTTPException) as error:sources.source_bytes('unlisted.pdf')
    assert error.value.status_code==503


@pytest.mark.parametrize('path',['../secret.pdf','/etc/passwd','','folder/../../secret.pdf'])
def test_source_rejects_arbitrary_paths(curated,path):
    with pytest.raises(HTTPException) as error:sources.source_bytes(path)
    assert error.value.status_code==422


def test_source_rejects_symlink_outside_curated_directory(curated,tmp_path):
    base,raw,digest=curated
    outside=tmp_path/'outside.pdf';outside.write_bytes(raw);(base/'source.pdf').unlink();(base/'source.pdf').symlink_to(outside)
    with pytest.raises(HTTPException) as error:sources.source_bytes('source.pdf')
    assert error.value.status_code==422


def test_source_no_local_fallback_and_unavailable_mapping(monkeypatch):
    monkeypatch.delenv('HEALTH_SOURCE_SOCKET',raising=False)
    with pytest.raises(HTTPException) as error:sources.extract(b'pdf','a'*64,'text',1)
    assert error.value.status_code==503
    monkeypatch.setenv('HEALTH_SOURCE_SOCKET','/tmp/synthetic.sock')
    for status,expected in [(429,429),(404,503),(500,503)]:
        monkeypatch.setattr(sources,'request',Mock(side_effect=UnixHTTPStatus(status)))
        with pytest.raises(HTTPException) as error:sources.extract(b'pdf','a'*64,'text',1)
        assert error.value.status_code==expected


def test_worker_hash_page_and_text_must_match_request(monkeypatch):
    monkeypatch.setenv('HEALTH_SOURCE_SOCKET','/tmp/synthetic.sock')
    value={'ok':True,'sha256':'a'*64,'pages':2,'page':1,'operation':'text','text':'Page one','method':'pypdf','truncated':False,'active_content_detected':False,'encrypted':False}
    monkeypatch.setattr(sources,'request',lambda *a,**k:json.dumps(value).encode())
    assert sources.extract(b'pdf','a'*64,'text',1)['text']=='Page one'
    for mutation in ({'sha256':'b'*64},{'page':2},{'text':'x'*50001},{'active_content_detected':True}):
        original=value.copy();value.update(mutation)
        with pytest.raises(HTTPException) as error:sources.extract(b'pdf','a'*64,'text',1)
        assert error.value.status_code==503
        value.clear();value.update(original)


def test_member_cannot_use_source_reader(monkeypatch):
    db=Mock();monkeypatch.setattr(sources,'portal_db',db)
    with pytest.raises(HTTPException) as error:sources.read_source(1,'metadata',1,{'id':'synthetic','role':'member'})
    assert error.value.status_code==403
    db.query.assert_not_called()
