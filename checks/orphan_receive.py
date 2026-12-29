"""Compare fresh receive and recovery from donor.bin on local loopback.

The donor is the only input from the previous machine. Each invocation gets
a separate home and destination, including previews and the refusal check.
"""
import argparse
import json
import os
from pathlib import Path
import platform
import subprocess as sp
import sys
from tempfile import TemporaryDirectory

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from compact_restart import offer, require, sha
    from orphan_fixture import SIZE, write_source
else:
    from .compact_restart import offer, require, sha
    from .orphan_fixture import SIZE, write_source


def attempt(exe, src, command, *args, refuse=False):
    with TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        env = dict(os.environ, HOME=str(root), APPDATA=str(root), XDG_CONFIG_HOME=str(root))
        dst = root / "fresh" / "result.bin"
        dst.parent.mkdir()
        with offer(exe, src, env) as invitation:
            result = sp.run([exe, command, dst, *args], input=invitation, env=env,
                            cwd=root, capture_output=True, timeout=120)
        if refuse or command == "plan-salvage":
            require(not dst.exists() and not list(dst.parent.glob(".relay-*")),
                    "preview or refusal wrote a destination or checkpoint")
            history = sp.run([exe, "list"], cwd=root, env=env, capture_output=True, timeout=20)
            require(history.returncode == 0 and not history.stdout.strip(),
                    "preview or refusal left a job")
            if refuse:
                require(result.returncode != 0 and b"approved payload" in result.stderr
                        and not result.stdout.strip(), "expected a budget refusal")
                return True
            require(result.returncode == 0, "preview failed")
            return json.loads(result.stdout)
        require(result.returncode == 0 and dst.is_file() and not dst.is_symlink()
                and dst.stat().st_size == SIZE, "transfer failed or wrong destination")
        return json.loads(result.stdout), sha(dst)


def quote(exe, src, seed, digest):
    plan = attempt(exe, src, "plan-salvage", seed)
    require(set(plan) == {"Sum", "Received", "Reused", "Checkpoint", "Copies", "MapBytes"}
            and plan["Sum"] == digest and plan["Checkpoint"] == 0
            and plan["Copies"] == [plan["Reused"]] and plan["MapBytes"] > 0
            and 0 < plan["Received"] <= SIZE and plan["Reused"] + plan["Received"] == SIZE,
            "unexpected quote or checkpoint credit")
    return plan


def exact(exe, src, seed, plan):
    actual, output = attempt(exe, src, "salvage", plan["Sum"], str(plan["Received"]), seed)
    require(actual == {k: plan[k] for k in ("Sum", "Received", "Reused")}
            and output == plan["Sum"], "quote or output changed")
    return actual, output


def run(exe, directory):
    donor = directory / "donor.bin"
    require(not donor.is_symlink() and donor.is_file() and donor.stat().st_size == SIZE,
            "expected a regular full-size donor copy")
    before = sha(donor)
    with TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        src, zero = root / "source.bin", root / "zero.bin"
        write_source(src)
        digest = sha(src)
        require(src.stat().st_size == SIZE and before != digest, "unexpected fixture")
        control, clean = attempt(exe, src, "receive")
        require(control == dict(Sum=digest, Reused=0, Received=SIZE) and clean == digest,
                "full receive mismatch")

        plan = quote(exe, src, donor, digest)
        require(plan["Reused"] > 0, "damaged donor yielded no reuse")
        short_cap = plan["Received"] - 1
        refused = attempt(exe, src, "salvage", digest, str(short_cap), donor, refuse=True)
        actual, output = exact(exe, src, donor, plan)

        with zero.open("xb") as f:
            f.truncate(SIZE)
        zero_plan = quote(exe, src, zero, digest)
        require(zero_plan["Reused"] == 0, "zero donor received reuse credit")
        zero_actual, negative = exact(exe, src, zero, zero_plan)
        after = sha(donor)
        require(before == after and sha(src) == digest, "an input changed")
        return dict(schema="lanmend-orphan-receive/1", os=platform.system().lower(),
                    binary_sha256=sha(exe), source_sha256=digest, donor_sha256=before,
                    after_sha256=after, control=control, control_sha256=clean, plan=plan,
                    short_cap=short_cap, refused=refused, actual=actual, output_sha256=output,
                    zero_plan=zero_plan, zero_actual=zero_actual, zero_sha256=negative)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path)
    parser.add_argument("input_dir", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.exe.resolve(strict=True), args.input_dir.resolve(strict=True))
    with args.out.open("x", encoding="utf-8", newline="\n") as out:
        print(json.dumps(report, sort_keys=True, indent=2), file=out)
    print(json.dumps(report["actual"], sort_keys=True))
