"""Start from a synthetic checkpoint, as in rsync_basis.py. Only isolated test folders."""
import json
import os
from pathlib import Path
import random
import secrets
import sqlite3
import sys
from tempfile import TemporaryDirectory

from version_boundary import digest, flip, require, send, HALF


def run(exe, root, ref):
    src, dst = root/"sample-256MiB.bin", root/"copy"
    rng = random.Random(1019)
    with src.open("xb") as out:
        for _ in range(256):
            out.write(rng.randbytes(1 << 20))
    require(digest(src) == ref["initial"], "different fixture")
    state = root/"RelayLab"
    state.mkdir(mode=0o700)
    nonce = secrets.token_hex(16)
    db = sqlite3.connect(state/"tasks.db")
    try:
        db.execute("CREATE TABLE staging (path TEXT, hash TEXT, nonce TEXT, PRIMARY KEY(path,hash))")
        db.execute("INSERT INTO staging VALUES(?,?,?)", (str(dst), ref["initial"], nonce))
        db.commit()
    finally:
        db.close()
    cache = root/(".relay-"+nonce)
    cache.mkdir(mode=0o700)
    with src.open("rb") as f:
        for i in range(32):
            (cache/str(i)).write_bytes(f.read(4 << 20))
    st = src.stat()
    saved = {p: digest(p) for p in cache.iterdir()}
    result = dict(offset=ref["offset"])
    for step, key, op in [("edit", "changed", "resume-updated"), ("restore", "initial", "resume")]:
        flip(src, ref["offset"])
        os.utime(src, ns=(st.st_atime_ns, st.st_mtime_ns))
        require(src.stat().st_mtime_ns == st.st_mtime_ns, "mtime")
        receipt = send(exe, root, op)
        require(digest(src) == ref[key] == digest(dst) == receipt["Sum"], "different file")
        result[step] = dict(received=receipt["Received"], reused=receipt["Reused"], sha256=receipt["Sum"])
        expected = HALF-(4 << 20) if step == "edit" and ref["offset"] == 0 else HALF
        require(receipt["Reused"] == expected and receipt["Received"] == 2*HALF-expected, "reuse")
        if step == "edit":
            require(all(digest(p) == h for p,h in saved.items()), "original basis changed")
            dst.rename(root/"edited")
    require(digest(root/"edited") == ref["changed"], "lost edit")
    return result


if __name__ == "__main__":
    data = json.loads(Path(__file__).with_name("rsync-basis.json").read_bytes())
    exe = Path(sys.argv[1]).resolve(strict=True)
    cases = [r for r in data["rows"] if r["fixture"] == "random" and r["policy"] == "copy"]
    require([c["offset"] for c in cases] == [0, 2*HALF-1], "missing case")
    results = []
    for case in cases:
        with TemporaryDirectory(dir=Path.cwd()) as tmp:
            results.append(run(exe, Path(tmp), case))
    print(json.dumps(dict(binary=digest(exe), rows=results), indent=2))
