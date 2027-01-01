"""Run both checkpoint recovery paths on identical synthetic blocks over TLS.

python -IB checks/repair_trial.py EXE

Each case uses a private, pre-seeded ledger and two fresh destinations.
MapBytes is one preview scan. File payload excludes metadata and retries.
"""
import argparse
from contextlib import closing
from hashlib import sha256, shake_256
import json
import os
from pathlib import Path
import platform
import sqlite3
import subprocess as sp
import sys
from tempfile import TemporaryDirectory

if __package__:
    from .compact_restart import offer, require, sha
    from .orphan_replay import same, unique
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from compact_restart import offer, require, sha
    from orphan_replay import same, unique


BLOCK = 4 << 20
SIZE = 2 * BLOCK


def register(root, old, digest, first, second):
    config = root / "Library/Application Support" if sys.platform == "darwin" else root
    ledger = config / "RelayLab"
    ledger.mkdir(parents=True)
    with closing(sqlite3.connect(ledger / "tasks.db")) as db:
        db.execute("CREATE TABLE staging (path TEXT, hash TEXT, nonce TEXT, PRIMARY KEY(path,hash))")
        db.execute("INSERT INTO staging VALUES(?,?,?)", (str(old), digest, "fixture"))
        db.commit()
    cache = old.parent / ".relay-fixture"
    cache.mkdir()
    if first is not None:
        (cache / "0").write_bytes(first)
    (cache / "1").write_bytes(second)
    return cache


def snapshot(cache):
    require(all(p.name in ("0", "1") and p.is_file() and not p.is_symlink()
                for p in cache.iterdir()), "unexpected checkpoint file")
    return [sha(p) if p.exists() else None for p in (cache / "0", cache / "1")]


def measure(exe, root, source, old, digest, cost, fine, maps=0):
    env = dict(os.environ, HOME=str(root), APPDATA=str(root), XDG_CONFIG_HOME=str(root))
    dst = root / ("fine" if fine else "whole") / "result.bin"
    dst.parent.mkdir()

    def invoke(action, *args, refuse=False):
        with offer(exe, source, env) as invitation:
            run = sp.run([exe, action, old, dst, *args], cwd=root, env=env,
                         input=invitation, capture_output=True, timeout=60)
        if refuse or action.startswith("plan-"):
            require(not any(dst.parent.iterdir()), "preview or refusal wrote files")
        if refuse:
            require(run.returncode != 0 and b"approved payload" in run.stderr
                    and not run.stdout.strip(), "expected rejection below byte cap")
            return True
        require(run.returncode == 0, action + " failed")
        return json.loads(run.stdout, object_pairs_hook=unique)

    receipt = dict(Sum=digest, Received=cost, Reused=SIZE - cost)
    expected = receipt.copy()
    if fine:
        whole = SIZE if cost == 0 else BLOCK
        expected.update(Checkpoint=whole, Recovered=SIZE - cost - whole, Copies=[], MapBytes=maps)
    plan = invoke("plan-repair" if fine else "plan-from")
    same(plan, expected, "unexpected quote, map cost or attribution")
    result = dict(plan=plan)
    if fine:
        result["below_rejected"] = (
            invoke("repair", digest, str(cost - 1), refuse=True) if cost else None)
        actual = invoke("repair", digest, str(cost))
    else:
        actual = invoke("resume-from", str(cost >> 20))
    same(actual, receipt, "transfer differs from plan")
    require(dst.is_file() and not dst.is_symlink(), "missing output")
    output = sha(dst)
    require(output == digest, "output digest mismatch")
    return dict(result, receipt=actual, sha256=output)


def trial(exe):
    data = shake_256(b"LanMend checkpoint repair v1").digest(SIZE)
    first, second = data[:BLOCK], data[BLOCK:]
    digest = sha256(data).hexdigest()
    binary = sha(exe)
    cases = {}
    # This fixture has 14 chunk entries and 81 and 98 pages in chunks 0 and 1.
    chunk_map = 14 * 36
    for name, old_first, maps in (
        ("first", bytes([first[0] ^ 1]) + first[1:], chunk_map + 81 * 32),
        ("intact", first, 0),
        ("missing", None, 0),
        ("truncated", first[:-1], 0),
        ("zero", bytes(BLOCK), chunk_map + (81 + 98) * 32),
    ):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            source, old = root / "source.bin", root / "interrupted.bin"
            source.write_bytes(data)
            cache = register(root, old, digest, old_first, second)
            before = snapshot(cache)
            require(before == [None if old_first is None else sha256(old_first).hexdigest(),
                               sha256(second).hexdigest()], "unexpected saved bytes")
            cost = 0 if name == "intact" else BLOCK
            whole = measure(exe, root, source, old, digest, cost, False)
            require(snapshot(cache) == before and not old.exists(), "resume-from changed OLD")
            repair = measure(exe, root, source, old, digest,
                             4096 if name == "first" else cost, True, maps)
            after = snapshot(cache)
            require(after == before and not old.exists() and sha(source) == digest, "input changed")
            cases[name] = dict(before=before, after=after, whole=whole, repair=repair)
    require(sha(exe) == binary, "executable changed")
    return dict(schema="lanmend-repair/1", os=platform.system(), exe_sha256=binary,
                source_sha256=digest, cases=cases)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path)
    print(json.dumps(trial(parser.parse_args().exe.resolve(strict=True)), separators=(",", ":")))
