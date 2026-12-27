"""Reproduce the Windows single-file checkpoint trial with an extracted LanMend.exe.

Requires Python 3.10+, an NTFS scratch volume, 32 GiB free and a trusted local
LanMend desktop executable. Only synthetic files in a fresh temporary directory.
Example: python -I -B compact_10g.py LanMend.exe D:/scratch trial.json
"""

import ctypes as ct
from contextlib import contextmanager, closing
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from hashlib import sha256, shake_128
import json
import os
import shutil
import sqlite3
import subprocess as sp
import sys
import tempfile
import time

MiB = 1 << 20
GiB = 1 << 30
BLOCK = 4 * MiB
COUNT = 2560
TAIL = 65537
SIZE = COUNT * BLOCK + TAIL
CUT = 512 * BLOCK


def need(flag, reason):
    if not flag:
        raise ValueError(reason)


def piece(i):
    return shake_128(i.to_bytes(4, "little")).digest(BLOCK if i < COUNT else TAIL)


def sha(file):
    h = sha256()
    with file.open("rb") as f:
        for b in iter(lambda: f.read(BLOCK), b""):
            h.update(b)
    return h.hexdigest()


def occupied(file):
    key = ct.WinDLL("kernel32", use_last_error=True).GetCompressedFileSizeW
    key.argtypes = [ct.c_wchar_p, ct.POINTER(ct.c_uint32)]
    key.restype = ct.c_uint32
    hi = ct.c_uint32()
    ct.set_last_error(0)
    low = key(str(file), ct.byref(hi))
    if low == 0xFFFFFFFF and ct.get_last_error():
        raise ct.WinError(ct.get_last_error())
    return hi.value * (1 << 32) + low


@contextmanager
def offer(exe, src, env):
    with (
        sp.Popen(
            [exe, "send", src, "127.0.0.1"],
            stdin=sp.DEVNULL,
            stdout=sp.PIPE,
            stderr=sp.DEVNULL,
            env=env,
            creationflags=sp.CREATE_NO_WINDOW | sp.BELOW_NORMAL_PRIORITY_CLASS,
        ) as sender,
        ThreadPoolExecutor(1) as pool,
    ):
        try:
            raw = pool.submit(sender.stdout.readline).result(timeout=440)
            need(
                raw.startswith(b"127.0.0.1:") and raw.count(b"#") == 2, "sender failed"
            )
            yield raw
        finally:
            if sender.poll() is None:
                sender.terminate()
            sender.wait(timeout=20)


def indices(db):
    with closing(sqlite3.connect(db.as_uri() + "?mode=rw", uri=True)) as conn:
        return [
            r[0] for r in conn.execute("SELECT idx FROM compact_blocks ORDER BY idx")
        ]


def main(exe, parent):
    need(
        os.name == "nt" and shutil.disk_usage(parent).free > 32 * GiB,
        "need Windows and 32 GiB free",
    )
    t0 = time.monotonic()

    def log(*values):
        print(round(time.monotonic() - t0, 2), *values, flush=True)

    with tempfile.TemporaryDirectory(prefix="lanmend-10g-", dir=parent) as work:
        root = Path(work).resolve()
        env = dict(
            os.environ, HOME=str(root), APPDATA=str(root), XDG_CONFIG_HOME=str(root)
        )
        path = root / "source.bin"
        dst = root / "fresh" / "received.bin"
        dst.parent.mkdir()
        h = sha256()
        with path.open("xb") as f:
            for i in range(COUNT + 1):
                b = piece(i)
                f.write(b)
                h.update(b)
                if (i + 1) % 512 == 0:
                    log("generated", i + 1)
            f.flush()
            os.fsync(f.fileno())
        need(path.stat().st_size == SIZE, "incorrect source")
        source = h.hexdigest()
        log("ready", source)
        cmd = [exe, "receive-compact", dst]

        def read(p, stop):
            for line in p.stderr:
                row = line.split()
                if len(row) != 2 or not all(i.isdigit() for i in row):
                    continue
                done, total = map(int, row)
                need(total == SIZE, "unexpected length")
                if stop and done >= CUT:
                    p.kill()
                    return done
                if done % GiB == 0 or done == SIZE:
                    log("verified progress", done)

        def start(code, stop):
            with (
                sp.Popen(
                    cmd,
                    env=env,
                    stdout=sp.PIPE,
                    stderr=sp.PIPE,
                    stdin=sp.PIPE,
                    creationflags=sp.CREATE_NO_WINDOW | sp.BELOW_NORMAL_PRIORITY_CLASS,
                ) as p,
                ThreadPoolExecutor(1) as pool,
            ):
                try:
                    p.stdin.write(code)
                    p.stdin.close()
                    progress = pool.submit(read, p, stop).result(timeout=1200)
                    rc = p.wait(timeout=35)
                    if stop:
                        need(
                            rc != 0 and progress and not dst.exists(),
                            "missing interruption",
                        )
                        return progress
                    need(rc == 0, "recovery failed")
                    return json.loads(p.stdout.read())
                finally:
                    if p.poll() is None:
                        p.kill()

        with offer(exe, path, env) as old:
            log("first sender ready")
            done = start(old, True)
        (stage,) = dst.parent.iterdir()
        st = stage.stat()
        need(
            stage.name.startswith(".lanmend-")
            and st.st_size == SIZE
            and st.st_nlink == 1
            and not stage.is_symlink(),
            "working file",
        )
        used = occupied(stage)
        (db,) = root.rglob("RelayLab/tasks.db")
        saved = indices(db)
        need(
            len(saved) * BLOCK >= done
            and 512 <= len(saved) < COUNT
            and max(saved) < COUNT
            and min(saved) >= 0,
            "wrong intermediate totals",
        )
        bad = saved[len(saved) // 2]
        log("paused", done, len(saved), used, bad)
        with stage.open("r+b") as f:
            f.seek(bad * BLOCK)
            before = f.read(BLOCK)
            need(before == piece(bad), "saved bytes invalid")
            f.seek(bad * BLOCK)
            f.write(bytes([before[0] ^ 1]))
            f.flush()
            os.fsync(f.fileno())
        with offer(exe, path, env) as new:
            need(old.split(b"#")[1] != new.split(b"#")[1], "new session required")
            log("second sender ready")
            r = start(new, False)
        reused = (len(saved) - 1) * BLOCK
        log("checking result", r)
        need(
            r == dict(Sum=source, Received=SIZE - reused, Reused=reused),
            "unexpected byte counts",
        )
        need(
            os.path.samestat(st, dst.stat())
            and dst.stat().st_nlink == 1
            and list(dst.parent.iterdir()) == [dst]
            and not indices(db),
            "unexpected second file or residue",
        )
        need(
            dst.stat().st_size == SIZE and source == sha(dst),
            "output verification failed",
        )
        record = dict(
            schema="lanmend-scale/1",
            platform="Windows",
            source="shake128(uint32-le(i))",
            source_sha256=source,
            output_sha256=source,
            binary_sha256=sha(exe),
            block=BLOCK,
            size=SIZE,
            reported=done,
            committed=saved,
            corrupted=bad,
            damaged_bytes=BLOCK,
            paused_allocation=used,
            final_allocation=occupied(dst),
            sparse=bool(st.st_file_attributes & 512),
            same_file=True,
            loopback=True,
            receipt=r,
            seconds_including_generation_and_checks=round(time.monotonic() - t0, 3),
        )
        log("verified", record["final_allocation"])
        return record


if __name__ == "__main__":
    exe, parent, out = map(Path, sys.argv[1:])
    need(not out.exists(), "use a new receipt")
    result = main(exe.resolve(strict=True), parent.resolve(strict=True))
    with out.open("x", encoding="utf8", newline="\n") as f:
        print(json.dumps(result, indent=2), file=f)
