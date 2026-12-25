"""Compare rsync basis policies on fixed 128 MiB prefixes, without timing a network."""
import json
import os
from pathlib import Path
import random
import re
import subprocess as sp
import sys
from tempfile import TemporaryDirectory

from version_boundary import digest, flip, require, EXPECTED, HALF

ENV = dict(os.environ, LC_ALL="C")


def sync(src, dst, policy):
    flags = ["--partial-dir=.parts"] if policy == "partial" else ["--copy-dest=.parts"]
    command = ["rsync", "--stats", "--no-whole-file", *flags, src, dst]
    log = sp.check_output(command, text=True, env=ENV, timeout=90)

    def count(field):
        match = re.search(r"^"+field+r": ([0-9,]+) bytes", log, re.MULTILINE)
        require(match is not None, "missing rsync stats")
        return int(match[1].replace(",", ""))

    sent, matched = count("Literal data"), count("Matched data")
    require(sent+matched == 2*HALF, "payload accounting")
    require(digest(dst/src.name) == digest(src), "content mismatch")
    return dict(literal=sent, matched=matched)


def run(root, fixture, offset, policy):
    src = root/"sample-256MiB.bin"
    if fixture == "demo":
        sp.run([sys.executable, Path(__file__).resolve().parents[1]/"make_sample.py"],
               cwd=root, check=True, stdout=sp.DEVNULL)
        require(digest(src) == EXPECTED, "wrong demo")
    else:
        rng = random.Random(1019)
        with src.open("xb") as out:
            for _ in range(256):
                out.write(rng.randbytes(1 << 20))
    before = src.stat()
    initial = digest(src)
    dst = root/"destination"
    partial = dst/".parts"/src.name
    partial.parent.mkdir(parents=True)
    with src.open("rb") as f, partial.open("xb") as out:
        for _ in range(128):
            out.write(f.read(1 << 20))
    require(partial.stat().st_size == HALF, "incomplete prefix")
    saved = digest(partial)
    flip(src, offset)
    os.utime(src, ns=(before.st_atime_ns, before.st_mtime_ns))
    require(src.stat().st_mtime_ns == before.st_mtime_ns, "timestamp")
    changed = digest(src)
    edit = sync(src, dst, policy)
    remains = partial.is_file()
    if remains:
        require(digest(partial) == saved, "basis changed")
    kept = root/"edited"
    (dst/src.name).rename(kept)
    flip(src, offset)
    os.utime(src, ns=(before.st_atime_ns, before.st_mtime_ns))
    restore = sync(src, dst, policy)
    require(digest(kept) == changed != initial == digest(src), "version mismatch")
    return dict(fixture=fixture, offset=offset, policy=policy, initial=initial, changed=changed,
                basis_retained=remains, edit=edit, restore=restore)


if __name__ == "__main__":
    version = sp.check_output(["rsync", "--version"], text=True, env=ENV).splitlines()[0]
    rows = []
    for fixture in ("demo", "random"):
        for offset in (0, 2*HALF-1):
            for policy in ("partial", "copy"):
                with TemporaryDirectory() as work:
                    rows.append(run(Path(work), fixture, offset, policy))
    print(json.dumps(dict(version=version, rows=rows), indent=2))
