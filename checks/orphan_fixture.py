"""Generate an isolated compact interruption. Never accepts an existing checkpoint."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import sys
import tempfile

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import compact_restart as compact
else:
    from . import compact_restart as compact

BLOCK, SIZE, TAIL = compact.BLOCK, compact.SIZE, compact.TAIL
SOURCE = "438c1085c2399bcd023cc2480b6574077b3b2b829696191d798c502b24204094"


def piece(i):
    return hashlib.shake_128(i.to_bytes(4, "little")).digest(TAIL if i == 32 else BLOCK)


def write_source(path):
    with path.open("xb") as f:
        for i in range(33):
            f.write(piece(i))
    compact.require(compact.sha(path) == SOURCE, "unexpected synthetic input")


def inventory(stage):
    """Encode observed bytes, including any writes that preceded a ledger commit."""
    lengths = []
    with stage.open("rb") as f:
        for i in range(33):
            expected = piece(i)
            data = f.read(len(expected))
            n = len(data) if data == expected else len(data.rstrip(b"\x00"))
            compact.require(data == expected[:n] + bytes(len(expected) - n),
                            "stage is not reproducible from block prefixes")
            lengths.append(n)
        compact.require(not f.read(1), "unexpected trailing data")
    return lengths


def produce(exe, out):
    out.mkdir()
    with tempfile.TemporaryDirectory() as folder:
        home = Path(folder).resolve()
        env = dict(os.environ, HOME=str(home), APPDATA=str(home), XDG_CONFIG_HOME=str(home))
        src, dest = home / "fixture", home / "new" / "output"
        dest.parent.mkdir()
        write_source(src)
        with compact.offer(exe, src, env) as invite:
            done = compact.interrupt([exe, "receive-compact", dest], invite, env, 8 * BLOCK)
        stage, = dest.parent.iterdir()
        compact.require(stage.name.startswith(".lanmend-") and not stage.is_symlink()
                        and stage.is_file() and stage.stat().st_nlink == 1, "no private stage")
        db, = home.rglob("RelayLab/tasks.db")
        indices = compact.committed(db)
        lengths = inventory(stage)
        compact.require(8 <= len(indices) < 33 and all(
            lengths[i] == (TAIL if i == 32 else BLOCK) for i in indices), "bad ledger")
        donor = out / "donor.bin"
        before = compact.sha(stage)
        with stage.open("rb") as source, donor.open("xb") as target:
            shutil.copyfileobj(source, target, BLOCK)
        compact.require(compact.sha(donor) == before, "copy differs")
        compact.corrupt(donor, indices)
        compact.require(compact.sha(stage) == before, "original changed")
        row = dict(schema="lanmend-orphan-origin/1", os=platform.system().lower(),
                   binary_sha256=compact.sha(exe), source_sha256=compact.sha(src),
                   stage_sha256=before, donor_sha256=compact.sha(donor), size=SIZE,
                   progress=done, committed=indices, prefixes=lengths, damaged=indices[0])
        with (out / "origin.json").open("x", encoding="utf-8", newline="\n") as f:
            print(json.dumps(row, indent=2, sort_keys=True), file=f)
        return row


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(produce(args.exe.resolve(strict=True), args.out.resolve())))
