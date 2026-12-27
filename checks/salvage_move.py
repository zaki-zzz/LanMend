"""Reopen a real 128 MiB checkpoint and combine two overlapping copies on loopback."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess as sp
import sys
from tempfile import TemporaryDirectory

from scatter import EXPECTED, HALF, send
from version_boundary import require, digest

MIB = 1 << 20


def run(exe, original, dest):
    env = dict(os.environ, HOME=str(original), APPDATA=str(original), XDG_CONFIG_HOME=str(original))
    sample = Path(__file__).resolve().parents[1]/"make_sample.py"
    sp.run([sys.executable, "-B", sample], cwd=original, env=env, check=True,
           stdout=sp.DEVNULL, timeout=60)
    src, old, new = original/"sample-256MiB.bin", original/"old", dest/"rescued.bin"
    require(digest(src) == EXPECTED, "fixture mismatch")
    invitations = set()
    pause = send(exe, original, "trial-pause", destination=old, invitations=invitations)
    require(pause == dict(state="paused", bytes=HALF), "no trial pause")
    saved = {path: digest(path) for path in original.glob(".relay-*/[0-9]*")}
    require(len(saved) == 32, "incomplete checkpoint")
    copies = [original/"A copy", dest/"B copy"]
    with src.open("rb") as f:
        for path, (left, right) in zip(copies, [(120, 192), (188, 240)]):
            f.seek(left*MIB)
            path.write_bytes(f.read((right-left)*MIB))
    before = list(map(digest, copies))

    def fresh(args, refuse=False):
        with sp.Popen([exe, "send", src, "127.0.0.1"], cwd=original, env=env,
                      stdout=sp.PIPE, stderr=sp.DEVNULL) as sender, ThreadPoolExecutor(1) as pool:
            try:
                code = pool.submit(sender.stdout.readline).result(timeout=45)
                require(code.startswith(b"127.0.0.1:") and code.count(b"#") == 2, "no invitation")
                invitations.add(hashlib.sha256(code.strip()).digest())
                r = sp.run([exe, *args, "--from", old, *copies], input=code, capture_output=True,
                           cwd=original, env=env, timeout=120)
                if refuse:
                    require(r.returncode != 0 and b"approved payload" in r.stderr, "limit ignored")
                    return
                require(r.returncode == 0, "recovery failed")
                return json.loads(r.stdout)
            finally:
                if sender.poll() is None:
                    sender.kill()
                sender.wait(timeout=15)

    plan = fresh(["plan-salvage", new])
    require(plan["Checkpoint"] == HALF and plan["Copies"] == [64*MIB, 48*MIB] and
            plan["Reused"] == 240*MIB and plan["Received"] == 16*MIB and
            plan["Sum"] == EXPECTED, "overlap or source accounting changed")
    fresh(["salvage", new, EXPECTED, str(plan["Received"]-1)], refuse=True)
    require(not new.exists() and not list(dest.glob(".relay-*")), "refusal left a checkpoint")
    actual = fresh(["salvage", new, EXPECTED, str(plan["Received"])])
    require(actual == {k: plan[k] for k in ("Sum", "Received", "Reused")}, "quote changed")
    require(len(invitations) == 4 and digest(new) == digest(src) == EXPECTED, "wrong output")
    require(not old.exists() and saved == {p: digest(p) for p in original.glob(".relay-*/[0-9]*")}
            and before == list(map(digest, copies)), "an input changed")
    return dict(platform=platform.system(), binary_sha256=digest(exe), seeds=before,
                different_volumes=original.stat().st_dev != dest.stat().st_dev,
                checkpoint_bytes=HALF, invitations=len(invitations), plan=plan, actual=actual)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("executable", type=Path)
    cli.add_argument("--checkpoint-parent", type=Path)
    cli.add_argument("--destination-parent", type=Path)
    args = cli.parse_args()
    with TemporaryDirectory(dir=args.checkpoint_parent) as a, TemporaryDirectory(dir=args.destination_parent) as b:
        print(json.dumps(run(args.executable.resolve(strict=True), Path(a).resolve(), Path(b).resolve()), indent=2))
