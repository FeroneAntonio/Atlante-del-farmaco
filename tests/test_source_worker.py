"""Real bounded child/Unix protocol tests using only generated PDFs."""
import hashlib
import importlib.util
import io
from pathlib import Path
import socket
import tempfile
import threading

import pytest
from pypdf import PdfWriter
from health.unix_http import request, UnixHTTPStatus

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('health_source_worker_test', ROOT / 'scripts/source_worker.py')
worker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)


def blank():
    writer = PdfWriter();writer.add_blank_page(width=100, height=100)
    result = io.BytesIO();writer.write(result)
    return result.getvalue()


@pytest.fixture
def parser(monkeypatch):
    monkeypatch.setattr(worker, '__file__', str(ROOT / 'health/source_worker.py'))
    return worker


def test_real_metadata_hash_text_and_page_bounds(parser):
    raw = blank()
    metadata = parser.parse_document(raw)
    assert metadata['ok'] and metadata['pages'] == 1
    assert metadata['sha256'] == hashlib.sha256(raw).hexdigest()
    text = parser.parse_document(raw, 'text', 1)
    assert text['ok'] and text['page'] == 1 and text['method'] == 'pypdf' and text['text'] == ''
    assert text['verification'] == 'machine_extraction_requires_human_review'
    assert parser.parse_document(raw, 'text', 2) == {'ok': False, 'kind': 'page'}
    assert parser.parse_document(b'%PDF-1.7\ncorrupt')['ok'] is False


def test_active_content_never_reaches_text_or_renderer(parser):
    writer = PdfWriter();writer.add_blank_page(width=100, height=100);writer.add_js('app.alert("synthetic")')
    out = io.BytesIO();writer.write(out)
    for operation in ('metadata','text','render','ocr'):
        assert parser.parse_document(out.getvalue(), operation, 1) == {'ok':False,'kind':'active'}


def test_source_http_page_allowlist_length_and_capacity(parser):
    with tempfile.TemporaryDirectory(prefix='hsrc-',dir='/tmp') as directory:
        path = str(Path(directory)/'api.sock')
        with worker.Server(path, worker.Handler) as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                assert b'"ok": true' in request(path,'/metadata',method='POST',body=blank())
                for endpoint in ('/metadata/1','/text','/text/0','/text/1000','/text/1?path=/etc/passwd','/unknown/1'):
                    with pytest.raises(UnixHTTPStatus) as error:request(path,endpoint,method='POST',body=b'x')
                    assert error.value.status==404
                for length in (b'\xb2',b'9'*5000):
                    with socket.socket(socket.AF_UNIX) as client:
                        client.connect(path);client.sendall(b'POST /metadata HTTP/1.0\r\nContent-Length: '+length+b'\r\n\r\n')
                        assert b' 400 ' in client.recv(1024)
                worker.capacity.acquire()
                try:
                    with pytest.raises(UnixHTTPStatus) as error:request(path,'/text/1',method='POST',body=blank())
                    assert error.value.status==429
                finally:worker.capacity.release()
            finally:server.shutdown();thread.join(timeout=2)


def test_parent_removes_temporary_directory_on_child_failure(parser,monkeypatch):
    directories=[]
    def failed(raw,operation,page,directory):
        directories.append(directory);(Path(directory)/'partial.pdf').write_bytes(b'synthetic')
        raise TimeoutError('synthetic timeout')
    monkeypatch.setattr(worker,'_parse_document',failed)
    with pytest.raises(TimeoutError):parser.parse_document(blank())
    assert directories and not Path(directories[0]).exists()
