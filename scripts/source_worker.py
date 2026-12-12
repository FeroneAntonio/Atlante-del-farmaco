"""Private socket-activated source PDF extraction. No paths, credentials or network."""
import json
import os
import re
from pathlib import Path
import selectors
import signal
import socket
import socketserver
import subprocess
import sys
import threading
import time
import tempfile
from http.server import BaseHTTPRequestHandler

MAX_INPUT = 8 * 1024 * 1024
MAX_OUTPUT = 3 * 1024 * 1024
capacity = threading.BoundedSemaphore(1)


def parse_document(raw, operation="metadata", page=1):
    with tempfile.TemporaryDirectory(prefix="health-source-job-") as directory:
        return _parse_document(raw, operation, page, directory)


def _parse_document(raw, operation, page, directory):
    """Bound both pipes while reading, including if the child is compromised."""
    command = [sys.executable, '-I', '-B', str(Path(__file__).with_name('pdf_source.py')), operation, str(page)]
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, start_new_session=True,
                               env={'PATH': os.defpath, 'LANG': 'C.UTF-8', 'OMP_THREAD_LIMIT': '1', 'OMP_NUM_THREADS': '1', 'TMPDIR': directory})
    result = bytearray()
    try:
        with selectors.DefaultSelector() as selector:
            for pipe in (process.stdin, process.stdout):
                os.set_blocking(pipe.fileno(), False)
            selector.register(process.stdin, selectors.EVENT_WRITE)
            selector.register(process.stdout, selectors.EVENT_READ)
            offset = 0
            deadline = time.monotonic() + 28
            while selector.get_map():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError('PDF parsing deadline')
                for key, _ in selector.select(min(remaining, .2)):
                    if key.fileobj is process.stdin:
                        try:
                            offset += os.write(key.fd, raw[offset:offset + 65536])
                        except BrokenPipeError:
                            offset = len(raw)
                        if offset >= len(raw):
                            selector.unregister(process.stdin)
                            process.stdin.close()
                    else:
                        part = os.read(key.fd, MAX_OUTPUT + 1 - len(result))
                        if not part:
                            selector.unregister(process.stdout)
                        else:
                            result.extend(part)
                            if len(result) > MAX_OUTPUT:
                                raise ValueError('PDF parser output limit')
            process.wait(timeout=max(.01, deadline - time.monotonic()))
        value = json.loads(result)
        if not isinstance(value, dict) or type(value.get('ok')) is not bool:
            raise ValueError('Invalid PDF parser result')
        if process.returncode not in (0, 2) or (process.returncode == 0) != value['ok']:
            raise ValueError('Inconsistent PDF parser result')
        return value
    finally:
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
        for pipe in (process.stdin, process.stdout):
            if not pipe.closed:
                pipe.close()


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.0'
    server_version = 'HealthPDF'

    def log_message(self, *args):
        pass

    def setup(self):
        super().setup()

    def reply(self, status, value):
        self.request.deadline = time.monotonic() + 5
        data = json.dumps(value).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Connection', 'close')
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        match = re.fullmatch(r'/(metadata|text|render|ocr)(?:/([1-9][0-9]{0,2}))?', self.path)
        lengths = self.headers.get_all('Content-Length', [])
        if len(lengths) != 1 or not re.fullmatch(r'[0-9]{1,10}', lengths[0]) or 'Transfer-Encoding' in self.headers:
            self.reply(400, {'error': 'invalid_length'})
            return
        length = int(lengths[0])
        if not 1 <= length <= MAX_INPUT:
            self.reply(413, {'error': 'document_size'})
            return
        raw = self.rfile.read(length)
        if len(raw) != length:
            self.reply(400, {'error': 'incomplete_document'})
            return
        if not match or (match[1] == 'metadata') != (match[2] is None):
            self.reply(404, {'error': 'unknown_operation'})
            return
        if not capacity.acquire(blocking=False):
            self.reply(429, {'error': 'busy'})
            return
        try:
            self.reply(200, parse_document(raw, match[1], int(match[2] or 1)))
        except (ValueError, TimeoutError, OSError, subprocess.TimeoutExpired):
            self.reply(422, {'ok': False, 'kind': 'invalid'})
        finally:
            capacity.release()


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


class Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True
    request_queue_size = 4

    def __init__(self, *args, **kwargs):
        self.connections = threading.BoundedSemaphore(4)
        super().__init__(*args, **kwargs)

    def get_request(self):
        connection, address = super().get_request()
        wrapped = ClientSocket(fileno=connection.detach())
        wrapped.deadline = time.monotonic() + 12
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
    if os.environ.get('LISTEN_PID') != str(os.getpid()) or os.environ.get('LISTEN_FDS') != '1':
        raise SystemExit('One systemd-owned listening socket is required')
    with Server('/run/health-source-api.sock', Handler, bind_and_activate=False) as server:
        server.socket.close()
        server.socket = socket.socket(fileno=3)
        server.serve_forever(poll_interval=.5)


if __name__ == '__main__':
    main()
