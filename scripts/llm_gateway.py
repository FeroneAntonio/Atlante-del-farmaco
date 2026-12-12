"""Private Health-only Ollama gateway. No host ports, secrets or management routes."""
import http.client
from http.server import BaseHTTPRequestHandler
import json
import os
from pathlib import Path
import re
import socket
import socketserver
import stat
import threading
import time

MODEL = os.getenv('HEALTH_GATEWAY_MODEL', 'qwen3:4b')
DIGEST = os.getenv('HEALTH_GATEWAY_DIGEST', '')
SOCKET = os.getenv('HEALTH_GATEWAY_SOCKET', '/run/health-llm/api.sock')
UPSTREAM_PORT = 11434
MAX_BODY = 32768
MAX_RESPONSE = 128000
inference = threading.BoundedSemaphore(1)


class InvalidRequest(ValueError):
    pass


def validate_chat(value):
    if not isinstance(value, dict) or set(value) != {'model', 'messages', 'format', 'stream', 'think', 'options'}:
        raise InvalidRequest()
    if value['model'] != MODEL or value['stream'] is not False or value['think'] is not False:
        raise InvalidRequest()
    messages = value['messages']
    if not isinstance(messages, list) or not 1 <= len(messages) <= 8:
        raise InvalidRequest()
    for message in messages:
        if not isinstance(message, dict) or set(message) != {'role', 'content'}:
            raise InvalidRequest()
        if message['role'] not in ('system', 'user', 'assistant') or not isinstance(message['content'], str) or len(message['content']) > 16000:
            raise InvalidRequest()
    options = value['options']
    if not isinstance(options, dict) or set(options) != {'temperature', 'num_predict', 'num_ctx', 'num_thread'}:
        raise InvalidRequest()
    if type(options['temperature']) not in (int, float) or options['temperature'] != 0:
        raise InvalidRequest()
    for key, expected in (('num_ctx', 4096), ('num_thread', 4)):
        if type(options[key]) is not int or options[key] != expected:
            raise InvalidRequest()
    if type(options['num_predict']) is not int or not 1 <= options['num_predict'] <= 600:
        raise InvalidRequest()
    schema = value['format']
    if not isinstance(schema, dict):
        raise InvalidRequest()
    stack = [(schema, 0)]
    count = 0
    while stack:
        item, depth = stack.pop()
        count += 1
        if count > 2048 or depth > 20:
            raise InvalidRequest()
        if isinstance(item, dict):
            if '$ref' in item and (not isinstance(item['$ref'], str) or not item['$ref'].startswith('#/')):
                raise InvalidRequest()
            stack.extend((child, depth + 1) for child in item.values())
        elif isinstance(item, list):
            stack.extend((child, depth + 1) for child in item)
    return value


def upstream(method, path, payload=None, timeout=72):
    deadline = time.monotonic() + timeout

    def remaining():
        seconds = deadline - time.monotonic()
        if seconds <= 0:
            raise TimeoutError()
        return seconds

    class DeadlineSocket(socket.socket):
        def recv_into(self, buffer, nbytes=0, flags=0):
            self.settimeout(remaining())
            return super().recv_into(buffer, nbytes, flags)

        def sendall(self, data, flags=0):
            self.settimeout(remaining())
            return super().sendall(data, flags)

    class Connection(http.client.HTTPConnection):
        def connect(self):
            self.sock = DeadlineSocket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.settimeout(remaining())
            self.sock.connect(('127.0.0.1', UPSTREAM_PORT))

    connection = Connection('localhost', timeout=timeout)
    try:
        body = json.dumps(payload).encode() if payload is not None else None
        connection.request(method, path, body=body, headers={'Content-Type': 'application/json'})
        response = connection.getresponse()
        if response.status != 200 or response.length is not None and response.length > MAX_RESPONSE:
            raise ValueError('Upstream unavailable')
        result = bytearray()
        while True:
            part = response.read1(min(65536, MAX_RESPONSE + 1 - len(result)))
            if not part:
                break
            result.extend(part)
            if len(result) > MAX_RESPONSE:
                raise ValueError('Upstream output limit')
        if response.length not in (0, None):
            raise ValueError('Truncated upstream response')
        return json.loads(result)
    finally:
        connection.close()


def pinned_tag():
    result = upstream('GET', '/api/tags', timeout=5)
    if not isinstance(result, dict) or not isinstance(result.get('models'), list):
        raise ValueError('Invalid tag list')
    selected = [model for model in result['models'] if isinstance(model, dict) and model.get('name') == MODEL and model.get('digest') == DIGEST]
    if len(selected) != 1:
        raise ValueError('Pinned model unavailable')
    return {key: selected[0][key] for key in ('name', 'model', 'digest', 'size') if key in selected[0]}


class ClientSocket(socket.socket):
    deadline = 0

    def recv_into(self, buffer, nbytes=0, flags=0):
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError()
        self.settimeout(remaining)
        return super().recv_into(buffer, nbytes, flags)

    def sendall(self, data, flags=0):
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError()
        self.settimeout(remaining)
        return super().sendall(data, flags)


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.0'

    def log_message(self, *args):
        pass

    def reply(self, status, value):
        self.request.deadline = time.monotonic() + 5
        raw = json.dumps(value).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(raw)))
        self.send_header('Connection', 'close')
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path != '/api/tags' or self.headers.get('Transfer-Encoding') or self.headers.get('Content-Length', '0') != '0':
            self.reply(404, {'error': 'operation_not_available'})
            return
        try:
            self.reply(200, {'models': [pinned_tag()]})
        except (OSError, ValueError, TypeError, http.client.HTTPException):
            self.reply(503, {'error': 'local_model_unavailable'})

    def do_POST(self):
        lengths = self.headers.get_all('Content-Length', [])
        if len(lengths) != 1 or not re.fullmatch(r'[0-9]{1,10}', lengths[0]) or self.headers.get('Transfer-Encoding'):
            self.reply(400, {'error': 'invalid_length'})
            return
        length = int(lengths[0])
        if not 0 < length <= MAX_BODY:
            self.reply(413, {'error': 'request_too_large'})
            return
        try:
            raw = self.rfile.read(length)
            if len(raw) != length:
                raise InvalidRequest()
            if self.path != '/api/chat':
                self.reply(404, {'error': 'operation_not_available'})
                return
            payload = validate_chat(json.loads(raw))
        except (ValueError, TypeError, RecursionError):
            self.reply(422, {'error': 'request_not_allowed'})
            return
        if not inference.acquire(blocking=False):
            self.reply(429, {'error': 'local_model_busy'})
            return
        try:
            pinned_tag()
            result = upstream('POST', '/api/chat', payload)
            if not isinstance(result, dict) or result.get('model') != MODEL or result.get('done') is not True:
                raise ValueError()
            message = result.get('message')
            if not isinstance(message, dict) or not isinstance(message.get('content'), str):
                raise ValueError()
            self.reply(200, {'model': MODEL, 'done': True, 'message': {'role': 'assistant', 'content': message['content']}})
        except (OSError, ValueError, TypeError, http.client.HTTPException):
            self.reply(503, {'error': 'local_model_unavailable'})
        finally:
            inference.release()


class Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True

    def __init__(self, *args, **kwargs):
        self.connections = threading.BoundedSemaphore(8)
        super().__init__(*args, **kwargs)

    def get_request(self):
        connection, address = super().get_request()
        wrapped = ClientSocket(fileno=connection.detach())
        wrapped.deadline = time.monotonic() + 8
        return wrapped, address

    def process_request(self, request, address):
        if not self.connections.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, address)
        except BaseException:
            self.connections.release()
            raise

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.connections.release()

    def handle_error(self, *args):
        pass


def main():
    if not re.fullmatch('[0-9a-f]{64}', DIGEST):
        raise SystemExit('A pinned model digest is required')
    path = Path(SOCKET)
    if path.exists() or path.is_symlink():
        if not stat.S_ISSOCK(path.lstat().st_mode) or path.lstat().st_uid != os.getuid():
            raise SystemExit('Unexpected socket entry')
        path.unlink()
    os.umask(0o077)
    with Server(str(path), Handler) as server:
        path.chmod(0o600)
        server.serve_forever(poll_interval=.5)


if __name__ == '__main__':
    main()
