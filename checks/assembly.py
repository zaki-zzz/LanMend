"""Kill this test's receiver twice during assembly on loopback. Never log invitations."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess as sp
import tempfile
import time

MIB = 1 << 20
SIZE = 128 * MIB


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for buf in iter(lambda: f.read(MIB), b""):
            h.update(buf)
    return h.hexdigest()


def interrupt(exe, dst, env, code, old):
    with sp.Popen([exe, "resume", dst], env=env, stdin=sp.PIPE,
                  stdout=sp.DEVNULL, stderr=sp.DEVNULL) as p:
        try:
            p.stdin.write(code)
            p.stdin.close()
            deadline = time.monotonic() + 40
            while p.poll() is None and time.monotonic() < deadline:
                for candidate in dst.parent.glob(".relay-*/assemble-*"):
                    if candidate in old:
                        continue
                    # NTFS can defer visible size changes until the handle closes.
                    if os.name == "nt":
                        time.sleep(0.025)
                    elif candidate.stat().st_size < 8 * MIB:
                        continue
                    p.kill()
                    p.wait(timeout=10)
                    n = candidate.stat().st_size
                    if dst.exists() or not 0 < n < SIZE or not p.returncode:
                        raise RuntimeError("missed the mid-assembly window")
                    return n
                time.sleep(0.001)
            raise RuntimeError("assembly never observed")
        finally:
            if p.poll() is None:
                p.kill()


def measure(exe, baseline, offline=False):
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
        root = Path(tmp)
        env = dict(os.environ, HOME=tmp, XDG_CONFIG_HOME=tmp, APPDATA=tmp)
        src, dst = root / "source", root / "output"
        with src.open("wb") as f:
            for i in range(SIZE // MIB):
                f.write(bytes([i]) * MIB)
        digest = sha(src)
        with sp.Popen([exe, "send", src, "127.0.0.1"], env=env, stdout=sp.PIPE) as sender:
            try:
                code = sender.stdout.readline()
                if not code:
                    raise RuntimeError("sender unavailable")
                old, cuts, footprints = set(), [], []
                for _ in range(2):
                    cuts.append(interrupt(exe, dst, env, code, old))
                    old = set(root.glob(".relay-*/assemble-*"))
                    footprints.append(sum(f.stat().st_size for f in old))
                    if footprints[-1] != (sum(cuts) if baseline else cuts[-1]):
                        raise RuntimeError(f"unexpected staging bytes {footprints}")
                if not offline:
                    result = sp.run([exe, "resume", dst], input=code, env=env,
                                    timeout=45, check=True, stdout=sp.PIPE, stderr=sp.PIPE)
            finally:
                sender.kill()
        expected = dict(Sum=digest, Received=0, Reused=SIZE)
        if offline:
            if sender.poll() is None:
                raise RuntimeError("sender still running")
            src.unlink()
            result = sp.run([exe, "finish-offline", dst], stdin=sp.DEVNULL, env=env,
                            timeout=45, check=True, stdout=sp.PIPE, stderr=sp.PIPE)
            expected = dict(Sum=digest, Size=SIZE, Cached=SIZE, Donor=0, Missing=0)
        receipt = json.loads(result.stdout)
        if receipt != expected or sha(dst) != digest:
            raise RuntimeError("incorrect final bytes or receipt")
        leftover = sum(f.stat().st_size for f in root.glob(".relay-*/*"))
        if leftover != (sum(cuts) if baseline else 0):
            raise RuntimeError(f"unexpected bytes after publication: {leftover}")
        if not baseline and list(root.glob(".relay-*")):
            raise RuntimeError("left a staging directory")
        return dict(system=platform.system(), binary_sha256=sha(exe), baseline=baseline,
                    partial_bytes=cuts, assembly_bytes_after_kill=footprints,
                    leftover_bytes=leftover, receipt=receipt)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path)
    parser.add_argument("--baseline", action="store_true", help="expect beta.4 residue")
    parser.add_argument("--offline", action="store_true", help="stop sender and remove source before finishing")
    args = parser.parse_args()
    if args.offline and args.baseline:
        parser.error("offline requires a new receiver")
    print(json.dumps(measure(args.exe.resolve(), args.baseline, args.offline)))
