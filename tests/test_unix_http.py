"""Real Unix-stream HTTP tests: limits, deadlines and public error mapping."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler
from pathlib import Path
import socketserver
import tempfile
import threading
import time
from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from health import voice
from health.unix_http import request, UnixHTTPStatus


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *args):
        pass

    def do_POST(self):
        self.do_GET()

    def do_GET(self):
        raw = self.rfile.read(int(self.headers.get('Content-Length', '0')))
        self.server.received = (self.path, raw, self.headers.get('Authorization'))
        if self.path == '/slow-headers':
            try:
                for part in (b'HTTP/1.1 200 OK\r\n', b'Content-Length:', b' ', b'2', b'\r', b'\n', b'\r', b'\n', b'ok'):
                    self.wfile.write(part);self.wfile.flush();time.sleep(.03)
            except OSError:
                pass
            self.close_connection = True
            return
        status = self.server.status
        self.send_response(status)
        length = {'/declared-big': 4097, '/slow': 2, '/incomplete': 5}.get(self.path, len(raw or b'ok'))
        if self.path == '/overflow':
            self.send_header('Connection', 'close')
            self.close_connection = True
        else:
            self.send_header('Content-Length', str(length))
        if self.path in ('/incomplete', '/close'):
            self.send_header('Connection', 'close')
            self.close_connection = True
        self.end_headers()
        try:
            if self.path == '/declared-big':
                return
            if self.path == '/slow':
                self.wfile.write(b'a');self.wfile.flush()
                time.sleep(.2)
                self.wfile.write(b'b')
            elif self.path == '/overflow':
                self.wfile.write(b'x' * 33)
            elif self.path == '/incomplete':
                self.wfile.write(b'abc')
            else:
                self.wfile.write(raw or b'ok')
        except OSError:
            pass


class Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True
    status = 200

    def handle_error(self, *args):
        pass


@contextmanager
def server():
    with tempfile.TemporaryDirectory(prefix='hvoice-', dir='/tmp') as folder:
        path = str(Path(folder) / 'api.sock')
        with Server(path, Handler) as instance:
            runner = threading.Thread(target=instance.serve_forever, daemon=True)
            runner.start()
            try:
                yield path, instance
            finally:
                instance.shutdown();runner.join(timeout=2)


def test_unix_request_preserves_bytes_and_authentication():
    with server() as (path, instance):
        body = b'{"text":"Synthetic QA"}'
        assert request(path, '/speak', method='POST', body=body, headers={'Authorization': 'Bearer synthetic-token'}) == body
        assert instance.received == ('/speak', body, 'Bearer synthetic-token')


@pytest.mark.parametrize('endpoint', ['/declared-big', '/overflow', '/incomplete'])
def test_unix_response_is_bounded_and_truncation_rejected(endpoint):
    with server() as (path, instance):
        with pytest.raises(ValueError):
            request(path, endpoint, max_response=32)


def test_unix_read_has_total_deadline():
    with server() as (path, instance):
        started = time.monotonic()
        with pytest.raises(TimeoutError):
            request(path, '/slow', timeout=.07)
        assert time.monotonic() - started < .18


def test_production_requires_private_socket_without_tcp_fallback(monkeypatch):
    monkeypatch.setenv('APP_ENV', 'production')
    monkeypatch.setenv('HEALTH_VOICE_TOKEN', 'synthetic-token')
    monkeypatch.delenv('HEALTH_VOICE_SOCKET', raising=False)
    tcp = Mock();monkeypatch.setattr(voice.urllib.request, 'urlopen', tcp)
    with pytest.raises(HTTPException) as error:
        voice.worker('/status', method='GET')
    assert error.value.status_code == 503
    tcp.assert_not_called()


@pytest.mark.parametrize('status,endpoint,expected', [(429, '/speak', 429), (422, '/transcribe', 422), (401, '/status', 503), (500, '/speak', 503)])
def test_private_worker_errors_are_mapped_without_error_body_or_tcp_fallback(monkeypatch, status, endpoint, expected):
    monkeypatch.setenv('APP_ENV', 'production');monkeypatch.setenv('HEALTH_VOICE_TOKEN', 'synthetic-token')
    tcp = Mock();monkeypatch.setattr(voice.urllib.request, 'urlopen', tcp)
    with server() as (path, instance):
        instance.status = status;monkeypatch.setenv('HEALTH_VOICE_SOCKET', path)
        with pytest.raises(HTTPException) as error:
            voice.worker(endpoint, {}, timeout=2)
        assert error.value.status_code == expected
        if expected == 429:assert error.value.headers['Retry-After'] == '5'
    tcp.assert_not_called()


def test_header_trickle_cannot_extend_the_total_deadline():
    with server() as (path, instance):
        started = time.monotonic()
        with pytest.raises(TimeoutError):
            request(path, '/slow-headers', timeout=.07)
        assert time.monotonic() - started < .18


def test_http_connection_close_response_is_returned_without_touching_closed_socket():
    with server() as (path, instance):
        assert request(path, '/close') == b'ok'
