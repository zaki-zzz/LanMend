"""Drive two isolated LanMend processes on loopback, keeping the invitation in memory.

python checks/field_loopback.py EXE --out NEW_DIR [--checkpoint-parent A --destination-parent B]

The receiver's logical size is sampled, not allocated space or a high-water guarantee.
Folder entries can change within a scan. Paths and the invitation stay out of reports.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess as sp
import sys
from tempfile import TemporaryDirectory
import time


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for part in iter(lambda: stream.read(1 << 20), b""):
            h.update(part)
    return h.hexdigest()


def logical_size(roots):
    """Count regular file lengths once per available file identity, without following links."""
    stack, seen, total = list(roots), set(), 0
    while stack:
        path = stack.pop()
        try:
            meta = path.lstat()
            if stat.S_ISDIR(meta.st_mode):
                stack.extend(path.iterdir())
            elif stat.S_ISREG(meta.st_mode):
                key = (meta.st_dev, meta.st_ino)
                if not meta.st_ino or key not in seen:
                    seen.add(key)
                    total += meta.st_size
        except FileNotFoundError:
            continue  # A worker finished a rename or removed a completed checkpoint.
    return total


def receiver_run(exe, receipt, roots, invitation):
    deadline = time.monotonic() + 600
    peak = samples = missed = 0
    with sp.Popen([exe, "field-receive", receipt, *roots], stdin=sp.PIPE,
                  stdout=sp.DEVNULL, stderr=sp.DEVNULL) as receiver:
        try:
            receiver.stdin.write(invitation)
            receiver.stdin.close()
            while receiver.poll() is None:
                if time.monotonic() >= deadline:
                    raise TimeoutError()
                try:
                    peak = max(peak, logical_size(roots))
                    samples += 1
                except OSError:
                    missed += 1
                try:
                    receiver.wait(timeout=0.05)
                except sp.TimeoutExpired:
                    pass
            if receiver.returncode:
                raise ValueError("receiver failed")
        finally:
            if receiver.poll() is None:
                receiver.kill()
                receiver.wait()
    return dict(sampled_peak_logical_bytes=peak if samples else None,
                samples=samples, missed_scans=missed, poll_delay_ms=50)


def transfer(exe, out, roots, temp):
    env = dict(os.environ, TEMP=temp, TMP=temp, TMPDIR=temp)
    # The child must be stopped before waiting for a blocked reader thread.
    with ThreadPoolExecutor(max_workers=1) as pool, sp.Popen(
            [exe, "field-send", "127.0.0.1", out / "sender.json"],
            stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.DEVNULL, env=env) as sender:
        try:
            invitation = pool.submit(sender.stdout.readline, 512).result(timeout=90)
            match = re.fullmatch(rb"127\.0\.0\.1:([0-9]{1,5})#[0-9a-f]{64}#[A-Za-z0-9_-]{20,256}\r?\n", invitation)
            if not match or not 0 < int(match[1]) <= 65535:
                raise ValueError("invalid loopback invitation")
            sample = receiver_run(exe, out / "receiver.json", roots, invitation)
            sender.communicate(input=b"\n", timeout=60)
            if sender.returncode:
                raise ValueError("sender failed")
            return sample
        finally:
            if sender.poll() is None:
                sender.kill()
                sender.wait()


def run(args):
    # Resolve the adjacent verifier in isolated Python mode as well.
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from field_pair import verify

    exe, out = args.exe.resolve(strict=True), args.out.absolute()
    binary_hash = sha256(exe)
    out.mkdir(mode=0o700)
    with TemporaryDirectory(dir=args.checkpoint_parent) as a, \
            TemporaryDirectory(dir=args.destination_parent) as b, TemporaryDirectory() as temp:
        roots = (Path(a).resolve(), Path(b).resolve())
        different = roots[0].stat().st_dev != roots[1].stat().st_dev
        usage = transfer(exe, out, roots, temp)
        if any(any(root.iterdir()) for root in (*roots, Path(temp))):
            raise ValueError("scratch directory not empty")
    if sha256(exe) != binary_hash:
        raise ValueError("executable changed")
    results = verify((out / "sender.json").read_bytes(), (out / "receiver.json").read_bytes())
    if results["route"] != "loopback":
        raise ValueError("unexpected route")
    report = dict(schema="lanmend-loopback/1", binary_sha256=binary_hash, different_volumes=different,
                  scratch_clean=True, receiver_storage=usage, verified=results)
    with (out / "report.json").open("x", encoding="utf8", newline="\n") as f:
        json.dump(report, f, indent=2, allow_nan=False)
        f.write("\n")


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "Invalid field trial arguments. Use --help.\n")


if __name__ == "__main__":
    cli = Parser(description=__doc__)
    cli.add_argument("exe", type=Path)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--checkpoint-parent", type=Path)
    cli.add_argument("--destination-parent", type=Path)
    try:
        run(cli.parse_args())
    except (TimeoutError, sp.TimeoutExpired):
        sys.exit("Loopback trial timed out.")
    except (Exception, KeyboardInterrupt):
        sys.exit("Loopback trial failed. Check the executable, free space and output directory.")
    print("PASS two processes on loopback. Both receipts verified.")
