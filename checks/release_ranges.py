"""Measure two local zsync inputs and record every returned file interval."""
from http.server import HTTPServer
from threading import Thread

if __package__:
    from . import join_zsync as zsync
else:
    import join_zsync as zsync


BOUNDARY = "lanmend-release-pages"


def intervals(header):
    if header is None:
        return [[0, zsync.SIZE]]
    if not header.startswith("bytes="):
        raise ValueError("expected byte ranges")
    return [list(zsync.requested("bytes=" + part.strip())) for part in header[6:].split(",")]


class RangeTarget(zsync.Target):
    def do_GET(self):
        if self.path != "/fixture":
            self.server.failed = True
            return self.send_error(404)
        header = self.headers.get("Range")
        try:
            ranges = intervals(header)
        except ValueError:
            self.server.failed = True
            return self.send_error(416)
        self.send_response(206 if header else 200)
        self.send_header("Accept-Ranges", "bytes")
        parts = []
        data = memoryview(self.server.data)
        if len(ranges) == 1:
            start, end = ranges[0]
            self.send_header("Content-Type", "application/octet-stream")
            if header:
                self.send_header("Content-Range", f"bytes {start}-{end-1}/{len(data)}")
            parts.append(data[start:end])
        else:
            self.send_header("Content-Type", f"multipart/byteranges; boundary={BOUNDARY}")
            for start, end in ranges:
                # zsync 0.6.2 http.c consumes a blank line even before the first boundary.
                parts.append((f"\r\n--{BOUNDARY}\r\nContent-Type: application/octet-stream\r\n"
                              f"Content-Range: bytes {start}-{end-1}/{len(data)}\r\n\r\n").encode("ascii"))
                parts.append(data[start:end])
            parts.append(f"\r\n--{BOUNDARY}--\r\n".encode("ascii"))
        self.send_header("Content-Length", str(sum(map(len, parts))))
        self.end_headers()
        for part in parts:
            self.wfile.write(part)
        self.server.ranges.extend(ranges)
        self.server.requests += 1


class RangeServer(HTTPServer):
    def __init__(self, data):
        if len(data) != zsync.SIZE or b"--" + BOUNDARY.encode("ascii") in data:
            raise ValueError("invalid fixture size or conflicting MIME boundary")
        self.data = data
        self.ranges = []
        self.requests = 0
        self.failed = False
        super().__init__(("127.0.0.1", 0), RangeTarget)

    def handle_error(self, request, client_address):
        self.failed = True


def measure(src, cwd, files, order, sizes, expected, *, block):
    if type(block) is not int or block not in (1024, 4096):
        raise ValueError("unsupported control block size")
    if zsync.digest(src) != expected:
        raise ValueError("wrong zsync source")
    before = [zsync.digest(files[k], sizes[k]) for k in order]
    control = src.parent / "local.zsync"
    with RangeServer(src.read_bytes()) as server:
        url = f"http://127.0.0.1:{server.server_port}/fixture"
        # A gzip prefix is a valid byte sequence but an incomplete gzip stream.
        zsync.command(src.parent, "zsyncmake", "-u", url, "-b", str(block), "-o", control.name, "-Z", src.name)
        info = control.read_bytes().partition(b"\n\n")[0].splitlines()
        details = zsync.metadata(info, url, block)
        thread = Thread(target=server.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        try:
            zsync.command(cwd, "zsync", "-i", str(files[order[0]]), "-i", str(files[order[1]]),
                          "-o", "out", str(control))
        finally:
            server.shutdown()
            thread.join()
    after = [zsync.digest(files[k], sizes[k]) for k in order]
    if (server.failed or before != after or zsync.digest(cwd / "out") != expected
            or zsync.digest(src) != expected):
        raise ValueError("zsync trial failed")
    return dict(donors=before, after=after, output_sha256=expected,
                control=control.stat().st_size, requests=server.requests,
                payload=sum(end - start for start, end in server.ranges),
                ranges=server.ranges, **details)
