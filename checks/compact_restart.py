"""Crash this compact receiver, damage one saved range and resume on loopback.

Use only synthetic data and an isolated ledger. No invitation, nonce, address
or local path is recorded. check() replays the receipt without Go.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import sqlite3
import subprocess as sp
import tempfile


BLOCK = 4 << 20
TAIL = 65537
SIZE = 32 * BLOCK + TAIL
SCHEMA = "lanmend-compact-restart/1"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fixture(index):
    return bytes([index + 1]) * (BLOCK if index < 32 else TAIL)


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for piece in iter(lambda: f.read(BLOCK), b""):
            h.update(piece)
    return h.hexdigest()


@lru_cache(maxsize=1)
def source_digest():
    h = hashlib.sha256()
    for i in range(33):
        h.update(fixture(i))
    return h.hexdigest()


def check(record):
    """Rebuild the expected damaged and intact ranges from their indices."""
    fields = {"schema", "os", "binary_sha256", "source_sha256", "size", "progress",
              "committed", "damaged", "fresh_invitation", "receipt", "output_sha256",
              "leftover_files", "leftover_blocks"}
    require(type(record) is dict and set(record) == fields, "unexpected fields")
    require(record["schema"] == SCHEMA and record["os"] in ("windows", "darwin", "linux"),
            "unsupported test")
    exe = record["binary_sha256"]
    require(type(exe) is str and re.fullmatch("[0-9a-f]{64}", exe), "invalid binary digest")
    require(all(type(record[k]) is int for k in (
        "size", "progress", "damaged", "leftover_files", "leftover_blocks")), "bad counters")
    require(record["size"] == SIZE and record["fresh_invitation"] is True, "wrong trial")
    require(record["leftover_files"] == record["leftover_blocks"] == 0, "incomplete cleanup")
    require(record["source_sha256"] == record["output_sha256"] == source_digest(),
            "unexpected fixture or output digest")

    rows = record["committed"]
    require(type(rows) is list and 2 <= len(rows) < 33, "need a partial checkpoint")
    committed, damaged, last = 0, 0, -1
    for row in rows:
        require(type(row) is list and len(row) == 3, "expected index and two digests")
        index, before, after = row
        require(type(index) is int and last < index <= 32, "invalid or repeated index")
        last = index
        data = fixture(index)
        committed += len(data)
        require(before == hashlib.sha256(data).hexdigest(), "bad saved range")
        if index == record["damaged"]:
            damaged = len(data)
            data = bytes([data[0] ^ 128]) + data[1:]
        require(after == hashlib.sha256(data).hexdigest(), "damage differs from one bit")
    progress = record["progress"]
    require(damaged and 2 * BLOCK <= progress <= committed and
            (progress % BLOCK == 0 or (last == 32 and progress % BLOCK == TAIL)),
            "damage or interruption outside committed ranges")

    reused = committed - damaged
    r = record["receipt"]
    require(type(r) is dict and set(r) == {"Sum", "Reused", "Received"} and
            type(r["Received"]) is int and type(r["Reused"]) is int and
            r["Sum"] == source_digest() and r["Reused"] == reused and
            r["Received"] == SIZE - reused, "wrong recovery totals")
    return dict(committed_bytes=committed, damaged_bytes=damaged,
                reused_bytes=reused, received_bytes=SIZE - reused)


@contextmanager
def offer(exe, src, env):
    with sp.Popen([exe, "send", src, "127.0.0.1"], env=env, stdout=sp.PIPE,
                  stderr=sp.DEVNULL) as sender, ThreadPoolExecutor(1) as pool:
        try:
            invitation = pool.submit(sender.stdout.readline).result(timeout=45)
            require(invitation.startswith(b"127.0.0.1:") and invitation.count(b"#") == 2,
                    "expected loopback sender")
            yield invitation
        finally:
            if sender.poll() is None:
                sender.terminate()
            sender.wait(timeout=10)


def stop_after_progress(receiver, threshold=2 * BLOCK):
    for line in receiver.stderr:
        fields = line.split()
        if len(fields) == 2 and fields[0].isdigit() and fields[1] == str(SIZE).encode():
            done = int(fields[0])
            if done >= threshold:
                receiver.kill()
                return done
    raise ValueError("no receiver progress before exit")


def interrupt(cmd, invitation, env, threshold=2 * BLOCK):
    with sp.Popen(cmd, env=env, stdin=sp.PIPE, stdout=sp.DEVNULL,
                  stderr=sp.PIPE) as receiver, ThreadPoolExecutor(1) as pool:
        try:
            receiver.stdin.write(invitation)
            receiver.stdin.close()
            progress = pool.submit(stop_after_progress, receiver, threshold).result(timeout=60)
            require(receiver.wait(timeout=10) != 0, "receiver finished before interruption")
            return progress
        finally:
            if receiver.poll() is None:
                receiver.kill()


def committed(db):
    # A killed writer may leave a hot journal. Let SQLite recover it normally.
    with closing(sqlite3.connect(db.as_uri() + "?mode=rw", uri=True)) as con:
        return [r[0] for r in con.execute("SELECT idx FROM compact_blocks ORDER BY idx")]


def corrupt(path, indices):
    def read(f, i):
        f.seek(i * BLOCK)
        return hashlib.sha256(f.read(BLOCK)).hexdigest()

    require(2 <= len(indices) < 33, "missed the crash window")
    with path.open("r+b") as f:
        rows = [[i, read(f, i)] for i in indices]
        f.seek(indices[0] * BLOCK)
        old = f.read(1)
        require(len(old) == 1, "missing committed data")
        f.seek(indices[0] * BLOCK)
        f.write(bytes([old[0] ^ 128]))
        f.flush()
        os.fsync(f.fileno())
    with path.open("rb") as f:
        for row in rows:
            row.append(read(f, row[0]))
    return rows


def run(exe):
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        env = dict(os.environ, HOME=str(root), APPDATA=str(root), XDG_CONFIG_HOME=str(root))
        src, dst = root / "fixture", root / "fresh" / "recovered"
        dst.parent.mkdir()
        with src.open("xb") as f:
            for i in range(33):
                f.write(fixture(i))
        cmd = [exe, "receive-compact", dst]
        with offer(exe, src, env) as first:
            progress = interrupt(cmd, first, env)
        stage, = dst.parent.iterdir()
        require(stage.name.startswith(".lanmend-") and not stage.is_symlink() and
                stage.is_file() and stage.stat().st_nlink == 1, "expected one private checkpoint")
        db, = root.rglob("RelayLab/tasks.db")
        indices = committed(db)
        rows = corrupt(stage, indices)
        with offer(exe, src, env) as fresh:
            require(first.split(b"#")[1] != fresh.split(b"#")[1], "same sender certificate")
            result = sp.run(cmd, env=env, input=fresh, capture_output=True, timeout=120)
            require(result.returncode == 0, "compact resume failed")
        require(dst.is_file() and not dst.is_symlink(), "missing destination")
        record = dict(schema=SCHEMA, os=platform.system().lower(), binary_sha256=sha(exe),
                      source_sha256=sha(src), size=src.stat().st_size, progress=progress,
                      committed=rows, damaged=indices[0], fresh_invitation=True,
                      receipt=json.loads(result.stdout), output_sha256=sha(dst),
                      leftover_files=len(list(dst.parent.iterdir())) - 1,
                      leftover_blocks=len(committed(db)))
        check(record)
        return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.exe.resolve(strict=True))
    with args.out.open("x", encoding="utf-8", newline="\n") as out:
        print(json.dumps(report, indent=2, sort_keys=True), file=out)
    print(json.dumps(check(report), sort_keys=True))
