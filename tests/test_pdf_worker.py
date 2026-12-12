"""Exercise the real child process and private HTTP boundary with synthetic PDFs."""
import importlib.util
import io
from pathlib import Path
import subprocess
import sys
import threading
import tempfile

import pytest
from fastapi import HTTPException
from pypdf import PdfWriter
from health import documents

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('health_pdf_worker_test', ROOT / 'scripts/pdf_worker.py')
worker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)


def raw_pdf():
    document = PdfWriter()
    document.add_blank_page(width=100, height=100)
    out = io.BytesIO()
    document.write(out)
    return out.getvalue()


@pytest.fixture
def parser(monkeypatch):
    # Production deployment puts these two scripts in the same read-only directory.
    monkeypatch.setattr(worker, '__file__', str(ROOT / 'health/pdf_worker.py'))
    return worker


def test_real_child_returns_metadata_and_rejects_invalid_pdf(parser):
    assert parser.parse_document(raw_pdf())['pages'] == 1
    assert parser.parse_document(b'%PDF-1.7\ncorrupt')['ok'] is False


def test_child_output_bomb_is_bounded_during_read_and_child_reaped(parser, monkeypatch):
    original = subprocess.Popen
    children = []
    def loud_child(*args, **kwargs):
        child = original([sys.executable, '-c', 'import os; os.write(1,b"x"*1000000)'], **kwargs)
        children.append(child)
        return child
    monkeypatch.setattr(worker.subprocess, 'Popen', loud_child)
    with pytest.raises(ValueError, match='output limit'):
        parser.parse_document(raw_pdf())
    assert children and children[0].poll() is not None


def test_production_never_falls_back_to_same_user_parser(monkeypatch):
    monkeypatch.setenv('APP_ENV', 'production')
    monkeypatch.delenv('HEALTH_PDF_SOCKET', raising=False)
    def forbidden(*args, **kwargs):
        raise AssertionError('Local parser must never run in production')
    monkeypatch.setattr(documents.subprocess, 'run', forbidden)
    with pytest.raises(HTTPException) as error:
        documents.inspect_pdf(raw_pdf())
    assert error.value.status_code == 503


def test_real_unix_http_valid_invalid_busy_and_oversized(parser, monkeypatch, tmp_path):
    socket_dir = tempfile.TemporaryDirectory(prefix='hpdf-', dir='/tmp')
    path = str(Path(socket_dir.name) / 'pdf.sock')
    monkeypatch.setenv('APP_ENV', 'production')
    monkeypatch.setenv('HEALTH_PDF_SOCKET', path)
    with worker.Server(path, worker.Handler) as server:
        runner = threading.Thread(target=server.serve_forever, daemon=True)
        runner.start()
        try:
            assert documents.inspect_pdf(raw_pdf())['pages'] == 1
            with pytest.raises(HTTPException) as invalid:
                documents.inspect_pdf(b'%PDF-1.7\ncorrupt')
            assert invalid.value.status_code == 422
            worker.capacity.acquire()
            try:
                with pytest.raises(HTTPException) as busy:
                    documents.inspect_pdf(raw_pdf())
                assert busy.value.status_code == 429
            finally:
                worker.capacity.release()
            with pytest.raises(HTTPException) as oversized:
                documents.inspect_pdf(b'x' * (5 * 1024 * 1024 + 1))
            assert oversized.value.status_code == 422
        finally:
            server.shutdown()
            runner.join(timeout=2)
            socket_dir.cleanup()
