"""Windows beta 1 to beta 2 smoke test. Supply the two extracted executables."""
import hashlib
import json
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import threading

MIB = 1 << 20
DIGESTS = [
    "53f530e8fb875967bbe14de7ab63f30ba39ff07f734fc7aad01056def9e40975",
    "1104f0191bbe537f1462bccf8f511394b978791ef395536093406bbc6d7442c0",
]


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(MIB), b""):
            h.update(block)
    return h.hexdigest()


def check(root, exes, send_version, receive_version, threshold):
    src = root / "source.bin"
    dst = root / "received.bin"
    with src.open("wb") as f:
        for i in range(256):
            f.write(bytes([i]) * MIB)
    children = []

    def stop():
        for child in children:
            if child.poll() is None:
                child.kill()
            child.wait(timeout=10)

    def start(version, *args):
        env = dict(os.environ, HOME=str(root), APPDATA=str(root), XDG_CONFIG_HOME=str(root))
        child = sp.Popen([exes[version-1], *args], cwd=root, env=env,
                         stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.PIPE)
        children.append(child)
        return child

    def transfer(sender, receiver):
        source = start(sender, "send", src, "127.0.0.1")
        invitation = source.stdout.readline()
        if invitation.count(b"#") != 2:
            raise RuntimeError("sender failed to start")
        target = start(receiver, "resume", dst)
        target.stdin.write(invitation)
        target.stdin.flush()
        return target, invitation

    timer = threading.Timer(120, stop)
    timer.start()
    try:
        receiver, previous = transfer(1, 1)
        for line in receiver.stderr:
            if line[:1].isdigit() and int(line.split()[0]) >= threshold * MIB:
                break
        else:
            raise RuntimeError("interruption point was not reached")
        stop()
        assert not dst.exists()
        receiver, current = transfer(send_version, receive_version)
        assert current != previous
        data, _ = receiver.communicate(timeout=90)
        assert receiver.returncode == 0
        receipt = json.loads(data)
        assert receipt["Received"] + receipt["Reused"] == 256 * MIB
        assert 0 < receipt["Reused"] < 256 * MIB
        assert digest(dst) == digest(src) == receipt["Sum"]
        history = start(receive_version, "list")
        data, _ = history.communicate(timeout=10)
        assert history.returncode == 0
        records = [row for row in map(json.loads, data.splitlines()) if Path(row["path"]) == dst]
        assert len(records) == 1 and records[0]["state"] == "verified"
        return dict(sender=send_version, receiver=receive_version, threshold_mib=threshold,
                    reused=receipt["Reused"], received=receipt["Received"], sha256=receipt["Sum"])
    finally:
        timer.cancel()
        timer.join()
        stop()
        for child in children:
            for stream in [child.stdin, child.stdout, child.stderr]:
                stream.close()


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit("Run Python with assertions enabled and specify both Windows binaries in order.")
    paths = [Path(name).resolve() for name in sys.argv[1:]]
    if [digest(p) for p in paths] != DIGESTS:
        raise SystemExit("Expected the published Windows beta 1 and beta 2 executables.")
    for pair in [(2, 2), (1, 2), (2, 1)]:
        for point in (32, 128, 192):
            with tempfile.TemporaryDirectory(dir=Path.cwd()) as folder:
                print(json.dumps(check(Path(folder), paths, *pair, point)), flush=True)
