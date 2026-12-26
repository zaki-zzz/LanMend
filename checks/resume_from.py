"""Check original and relocated checkpoints against an independent TCP meter.

From the repository root run python checks/resume_from.py PATH_TO_RELAY.
Only the generated fixture is shared, exclusively over 127.0.0.1.
"""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import subprocess as sp
import sys
from tempfile import TemporaryDirectory

from loopback_meter import measure
from scatter import BLOCK, send
from version_boundary import EXPECTED, HALF, digest, flip, require


MIB = 1 << 20
TOTAL = 2 * HALF


def run(exe, root):
    env = dict(os.environ, HOME=str(root), APPDATA=str(root), XDG_CONFIG_HOME=str(root))
    maker = Path(__file__).resolve().parents[1] / "make_sample.py"
    sp.run([sys.executable, maker], cwd=root, env=env, check=True, timeout=60, stdout=sp.DEVNULL)
    source = root / "sample-256MiB.bin"
    require(source.stat().st_size == TOTAL and digest(source) == EXPECTED, "fixture")
    a, b, c = (root / name for name in ("旧位置 A", "新位置 B", "修复 C"))
    for folder in (a, b, c):
        folder.mkdir()
    original = a / "传输 01.bin"
    control, moved, repaired = b / original.name, b / "改名 02.bin", c / original.name
    counts, receipts, plans = {}, {}, {}
    invitations = set()

    def history():
        result = sp.run([exe, "list"], cwd=root, env=env, capture_output=True, timeout=20)
        require(result.returncode == 0, "list failed")
        rows = [json.loads(line) for line in result.stdout.splitlines()]
        return {Path(r["path"]): (r["state"], r["bytes"], r["total"]) for r in rows}

    def checkpoint():
        chunks = sorted(a.glob(".relay-*/[0-9]*"))
        require(len(chunks) == 32 and {p.name for p in chunks} == set(map(str, range(32))),
                "checkpoint inventory")
        return {p: (digest(p), p.stat().st_mtime_ns, p.stat().st_nlink) for p in chunks}

    def check_traffic(label, payload):
        # The meter counts TLS and HTTP as well. One block would add 4 MiB.
        require(payload < counts[label]["down"] < payload + MIB, label + " downstream")
        require(0 < counts[label]["up"] < MIB, label + " upstream")

    def ordinary(label, op, dest, payload):
        counts[label] = {}
        row = send(exe, root, op, destination=dest, invitations=invitations,
                   counter=lambda code: measure(code, counts[label]))
        check_traffic(label, payload)
        return row

    def relocate(label, dest, payload, cap=None):
        args = [exe, "plan-from" if cap is None else "resume-from",
                original.relative_to(root), dest]
        if cap is not None:
            args.append(str(cap))
        counts[label] = {}
        with sp.Popen([exe, "send", source, "127.0.0.1"], cwd=root, env=env,
                      stdout=sp.PIPE, stderr=sp.DEVNULL) as sender, ThreadPoolExecutor(1) as pool:
            try:
                code = pool.submit(sender.stdout.readline).result(timeout=45)
                invitations.add(sha256(code.strip()).digest())
                with measure(code, counts[label]) as invite:
                    result = sp.run(args, cwd=root, env=env, input=invite,
                                    capture_output=True, timeout=120)
            finally:
                if sender.poll() is None:
                    sender.kill()
                sender.wait(timeout=10)
        refused = cap is not None and cap * MIB < payload
        check_traffic(label, 0 if refused or cap is None else payload)
        if cap is None or refused:
            require(not dest.exists(), label + " published unexpectedly")
            require(dest not in history(), label + " unexpectedly created a job")
            require(not any(dest.parent.glob(".relay-*")), label + " created a cache")
        if refused:
            require(result.returncode != 0 and b"payload limit" in result.stderr.lower(),
                    "expected a payload limit refusal")
        else:
            require(result.returncode == 0, label + " failed")
            row = json.loads(result.stdout)
            if cap is None:
                plans[label] = checked(row, payload)
            else:
                complete(label, dest, row, payload)
        check_original(label)

    def checked(row, payload):
        require(row["Sum"] == EXPECTED, "incorrect manifest hash")
        require((row["Reused"], row["Received"]) == (TOTAL - payload, payload),
                "unexpected byte counts")
        return dict(reused=row["Reused"], received=row["Received"])

    def complete(label, dest, row, payload):
        receipts[label] = checked(row, payload)
        require(digest(dest) == EXPECTED, label + " final SHA-256")
        require(history()[dest] == ("verified", TOTAL, TOTAL), label + " history")

    def check_original(label):
        require(not original.exists(), label + " published old destination")
        require(history()[original] == ("paused", HALF, TOTAL), label + " old history")
        require(checkpoint() == saved, label + " old checkpoint changed")

    require(not history(), "expected isolated config")
    paused = ordinary("pause", "trial-pause", original, HALF)
    require(paused == dict(state="paused", bytes=HALF), "pause")
    saved = checkpoint()
    check_original("pause")
    complete("ordinary", control, ordinary("ordinary", "resume", control, TOTAL), TOTAL)
    check_original("ordinary")

    relocate("clean_plan", moved, HALF)
    relocate("clean", moved, HALF, 128)
    damaged = next(p for p in saved if p.name == "7")
    flip(damaged, 4096)
    before, saved = saved, checkpoint()
    require([p for p in saved if saved[p] != before[p]] == [damaged], "damage fixture")
    relocate("damaged_plan", repaired, HALF + BLOCK)
    relocate("refused", repaired, HALF + BLOCK, 128)
    relocate("repair", repaired, HALF + BLOCK, 132)

    complete("original", original, ordinary("original", "resume", original, HALF + BLOCK),
             HALF + BLOCK)
    outputs = [original, control, moved, repaired]
    require(all(digest(p) == EXPECTED for p in outputs), "late modification")
    require(all(not p.samefile(q) for p in outputs for q in outputs if p != q),
            "outputs must be independent")
    require(len(invitations) == len(counts) == 8, "each attempt needs a fresh invitation")
    return dict(platform=platform.system(), machine=platform.machine(), executable=digest(exe),
                sample=EXPECTED, paused=HALF, plans=plans, receipts=receipts,
                refused_limit_mib=128, loopback_tcp_bytes=counts)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python checks/resume_from.py PATH_TO_RELAY")
    with TemporaryDirectory() as tmp:
        report = run(Path(sys.argv[1]).resolve(strict=True), Path(tmp).resolve())
    print(json.dumps(report, sort_keys=True, separators=(",", ":")))
