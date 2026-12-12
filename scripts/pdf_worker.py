"""Private socket-activated PDF boundary. No database, filesystem input or network API."""
import json
import os
from pathlib import Path
import selectors
import signal
import socket
import socketserver
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler

MAX_INPUT = 5 * 1024 * 1024
MAX_OUTPUT = 4096
capacity = threading.BoundedSemaphore(1)


def parse_document(raw):
    """Bound both pipes while reading, including if the child is compromised."""
    command = [sys.executable, '-I', '-B', str(Path(__file__).with_name('pdf_inspect.py'))]
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, start_new_session=True,
                               env={'PATH': os.defpath, 'LANG': 'C.UTF-8'})
    result = bytearray()
    try:
        with selectors.DefaultSelector() as selector:
            for pipe in (process.stdin, process.stdout):
                os.set_blocking(pipe.fileno(), False)
            selector.register(process.stdin, selectors.EVENT_WRITE)
            selector.register(process.stdout, selectors.EVENT_READ)
            offset = 0
            deadline = time.monotonic() + 7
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
        self.request.settimeout(10)
        super().setup()

    def reply(self, status, value):
        data = json.dumps(value).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Connection', 'close')
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.path != '/validate':
            self.reply(404, {'error': 'unknown_operation'})
            return
        lengths = self.headers.get_all('Content-Length', [])
        if len(lengths) != 1 or not lengths[0].isdigit() or 'Transfer-Encoding' in self.headers:
            self.reply(400, {'error': 'invalid_length'})
            return
        length = int(lengths[0])
        if not 1 <= length <= MAX_INPUT:
            self.reply(413, {'error': 'document_size'})
            return
        if not capacity.acquire(blocking=False):
            # Drain the already-sent bounded body so closing the Unix stream does
            # not reset it before the caller receives the busy response.
            remaining = length
            while remaining:
                part = self.rfile.read(min(remaining, 65536))
                if not part:
                    break
                remaining -= len(part)
            self.reply(429, {'error': 'busy'})
            return
        try:
            raw = self.rfile.read(length)
            if len(raw) != length:
                self.reply(400, {'error': 'incomplete_document'})
                return
            self.reply(200, parse_document(raw))
        except (ValueError, TimeoutError, OSError, subprocess.TimeoutExpired):
            self.reply(422, {'ok': False, 'kind': 'invalid'})
        finally:
            capacity.release()


class Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True
    request_queue_size = 4


def main():
    if os.environ.get('LISTEN_PID') != str(os.getpid()) or os.environ.get('LISTEN_FDS') != '1':
        raise SystemExit('One systemd-owned listening socket is required')
    with Server('/run/health-pdf-api.sock', Handler, bind_and_activate=False) as server:
        server.socket.close()
        server.socket = socket.socket(fileno=3)
        server.serve_forever(poll_interval=.5)


if __name__ == '__main__':
    main()
