"""Compare ordinary and page-refined CLI salvage on synthetic loopback inputs.

One source, three donors. Every preview, refusal and successful transfer
uses a fresh destination and profile. The report excludes invitations,
paths, process output and user data. MapBytes is the preview scan only.
"""
import argparse
import json
import os
from pathlib import Path
import platform
import subprocess as sp
import sys
from tempfile import TemporaryDirectory

if __package__:
    from . import orphan_receive as live, orphan_replay as replay
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import orphan_receive as live
    import orphan_replay as replay


def preview(exe, src, seed, command):
    # orphan_receive.attempt only recognizes the ordinary preview command.
    with TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        env = dict(os.environ, HOME=str(root), APPDATA=str(root), XDG_CONFIG_HOME=str(root))
        dst = root / "fresh" / "result.bin"
        dst.parent.mkdir()
        with live.offer(exe, src, env) as invitation:
            run = sp.run([exe, "plan-" + command, dst, seed], input=invitation,
                         cwd=root, env=env, capture_output=True, timeout=120)
        live.require(run.returncode == 0 and not any(dst.parent.iterdir()),
                     "preview failed or wrote output")
        history = sp.run([exe, "list"], cwd=root, env=env, capture_output=True, timeout=20)
        live.require(history.returncode == 0 and not history.stdout.strip(), "preview left a job")
        plan = json.loads(run.stdout, object_pairs_hook=replay.unique)
        live.require(type(plan) is dict and type(plan.get("Received")) is int
                     and 0 < plan["Received"] <= live.SIZE
                     and type(plan.get("MapBytes")) is int and plan["MapBytes"] > 0,
                     "invalid preview byte counts")
        reused = live.SIZE - plan["Received"]
        replay.same(plan, dict(Sum=replay.SOURCE, Received=plan["Received"], Reused=reused,
                               Checkpoint=0, Copies=[reused], MapBytes=plan["MapBytes"]),
                    "unexpected preview or checkpoint credit")
        return plan


def measure(exe, src, seed, digest, command):
    plan = preview(exe, src, seed, command)
    budget = plan["Received"]
    refused = live.attempt(exe, src, command, replay.SOURCE, str(budget - 1), seed, refuse=True)
    live.require(refused is True, "expected short-cap refusal")
    actual, output = live.attempt(exe, src, command, replay.SOURCE, str(budget), seed)
    replay.same(actual, {k: plan[k] for k in ("Sum", "Received", "Reused")}, "quote changed")
    live.require(output == replay.SOURCE and live.sha(seed) == digest
                 and live.sha(src) == replay.SOURCE, "input or output digest mismatch")
    return dict(plan=plan, short_cap=budget - 1, refused=refused,
                actual=actual, output_sha256=output)


def compare(exe, src, seed):
    live.require(seed.is_file() and seed.stat().st_size == live.SIZE, "wrong donor size")
    before = live.sha(seed)
    ordinary = measure(exe, src, seed, before, "salvage")
    fine = measure(exe, src, seed, before, "salvage-fine")
    after = live.sha(seed)
    live.require(before == after, "donor changed")
    return dict(donor_sha256=before, after_sha256=after, ordinary=ordinary, fine=fine)


def donors(src, fixed, swapped, origin):
    # Read the already-generated source once. Holes stand for the unwritten
    # suffix. Keep the two input files separate and never edit them in place.
    block = replay.BLOCK
    replay.same(origin["prefixes"], [block] * 8 + [0] * 25, "unexpected donor layout")
    replay.same(origin["damaged"], 0, "unexpected damaged block")
    with src.open("rb") as source, fixed.open("xb") as a, swapped.open("xb") as b:
        for i in range(8):
            data = bytearray(source.read(block))
            live.require(len(data) == block, "short source")
            if i == 0:
                data[0] ^= 128
            a.write(data)
            b.seek({1: 2, 2: 1}.get(i, i) * block)
            b.write(data)
        a.truncate(live.SIZE)
        b.truncate(live.SIZE)
    live.require(live.sha(fixed) == origin["donor_sha256"], "fixed donor differs")
    with swapped.open("rb") as moved, src.open("rb") as source:
        for i, j in ((1, 2), (2, 1)):
            moved.seek(i * block)
            source.seek(j * block)
            live.require(moved.read(block) == source.read(block), "block swap failed")


def run(exe):
    binary = live.sha(exe)
    reference = replay.read(Path(__file__).with_name("orphan-reference.json"))
    original = reference["receivers"]["linux"]
    live.require(reference["origin"]["source_sha256"] == replay.SOURCE, "wrong source")
    with TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        src = root / "source.bin"
        live.write_source(src)
        fixed, swapped, zero = (root / n for n in ("fixed.bin", "swapped.bin", "zero.bin"))
        donors(src, fixed, swapped, reference["origin"])
        with zero.open("xb") as stream:
            stream.truncate(live.SIZE)
        cases = {}
        for name, path in (("fixed", fixed), ("swapped", swapped), ("zero", zero)):
            case = compare(exe, src, path)
            control = original["zero_plan" if name == "zero" else "plan"]
            replay.same(case["ordinary"]["plan"], control, "ordinary control changed")
            cases[name] = case
    fixed_case = cases["fixed"]
    live.require(fixed_case["fine"]["actual"]["Received"] < fixed_case["ordinary"]["actual"]["Received"],
                 "no file payload improvement on the damaged donor")
    live.require(cases["zero"]["fine"]["actual"]["Received"] == live.SIZE,
                 "zero donor received reuse credit")
    live.require(live.sha(exe) == binary, "binary changed during comparison")
    return dict(schema="lanmend-page-trial/1", os=platform.system().lower(),
                binary_sha256=binary, source_sha256=replay.SOURCE, cases=cases)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists() or args.out.is_symlink():
        parser.error("output already exists")
    report = run(args.exe.resolve(strict=True))
    with args.out.open("x", encoding="utf-8", newline="\n") as f:
        print(json.dumps(report, sort_keys=True, indent=2, allow_nan=False), file=f)
    print("Case / mode / received file bytes / preview map bytes")
    for label, row in report["cases"].items():
        for mode in ("ordinary", "fine"):
            print(label, mode, row[mode]["actual"]["Received"], row[mode]["plan"]["MapBytes"])
