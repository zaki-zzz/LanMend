"""Count opaque TCP payloads for the test's own loopback sender and receiver."""
from contextlib import contextmanager, suppress
import socket
import socketserver
import threading


class Connection(socketserver.BaseRequestHandler):
    def handle(self):
        with socket.create_connection(self.server.target, timeout=30) as sender:
            self.request.settimeout(30)
            outgoing = threading.Thread(target=self.copy, args=(self.request, sender, "up"))
            outgoing.start()
            try:
                self.copy(sender, self.request, "down")
            finally:
                outgoing.join()

    def copy(self, source, target, direction):
        total = 0
        try:
            while chunk := source.recv(65536):
                target.sendall(chunk)
                total += len(chunk)
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
            # Either CLI can close a keep-alive connection on exit.
            pass
        finally:
            with suppress(OSError):
                target.shutdown(socket.SHUT_WR)
            with self.server.lock:
                self.server.counts[direction] += total


@contextmanager
def measure(code, counts):
    endpoint, sep, rest = code.partition(b"#")
    host, _, port = endpoint.rpartition(b":")
    if host != b"127.0.0.1" or not port.isdigit() or not sep or counts:
        raise ValueError("expected a fresh loopback measurement")
    counts.update(up=0, down=0)
    with socketserver.ThreadingTCPServer(("127.0.0.1", 0), Connection) as server:
        server.target = ("127.0.0.1", int(port))
        server.lock = threading.Lock()
        server.counts = counts
        worker = threading.Thread(target=server.serve_forever, args=(0.05,))
        worker.start()
        try:
            yield b"127.0.0.1:%d#" % server.server_address[1] + rest
        finally:
            server.shutdown()
            worker.join()
    # server_close also joins every connection handler before the totals are used.
