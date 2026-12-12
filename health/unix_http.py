"""HTTP interno su socket Unix con scadenza complessiva e risposta limitata."""
import http.client
import socket
import time


class UnixHTTPStatus(Exception):
    def __init__(self, status):
        super().__init__('Unexpected internal HTTP status')
        self.status = status


def request(socket_path, path, *, method='GET', body=None, headers=None, timeout=10, max_response=8_000_000):
    deadline = time.monotonic() + timeout

    def remaining():
        value = deadline - time.monotonic()
        if value <= 0:
            raise TimeoutError('Internal HTTP deadline')
        return value

    class DeadlineSocket(socket.socket):
        # HTTPResponse.makefile() usa recv_into anche durante la lettura
        # degli header: ogni I/O deve consumare lo stesso budget temporale.
        def recv_into(self, buffer, nbytes=0, flags=0):
            self.settimeout(remaining())
            return super().recv_into(buffer, nbytes, flags)

        def recv(self, size, flags=0):
            self.settimeout(remaining())
            return super().recv(size, flags)

        def sendall(self, data, flags=0):
            self.settimeout(remaining())
            return super().sendall(data, flags)

    class Connection(http.client.HTTPConnection):
        def connect(self):
            self.sock = DeadlineSocket(socket.AF_UNIX, socket.SOCK_STREAM)
            self.sock.settimeout(remaining())
            self.sock.connect(socket_path)

    connection = Connection('localhost', timeout=timeout)
    try:
        connection.request(method, path, body=body, headers=headers or {})
        transport = connection.sock
        transport.settimeout(remaining())
        response = connection.getresponse()
        if response.status != 200:
            raise UnixHTTPStatus(response.status)
        if response.length is not None and response.length > max_response:
            raise ValueError('Internal HTTP output limit')
        result = bytearray()
        while not response.isclosed():
            transport.settimeout(remaining())
            part = response.read1(min(65536, max_response + 1 - len(result)))
            if not part:
                break
            result.extend(part)
            if len(result) > max_response:
                raise ValueError('Internal HTTP output limit')
        if response.length not in (0, None):
            raise ValueError('Incomplete internal HTTP response')
        return bytes(result)
    finally:
        connection.close()
