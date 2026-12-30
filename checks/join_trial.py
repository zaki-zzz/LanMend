"""Compare two fine-mode CLI builds on paired local copies over loopback."""
import argparse
from hashlib import sha256, shake_256
import json
import os
from pathlib import Path
import subprocess as sp
import sys
from tempfile import TemporaryDirectory

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from compact_restart import offer, require, sha
    from orphan_replay import same, unique
else:
    from .compact_restart import offer, require, sha
    from .orphan_replay import same, unique

SIZE = 4 << 20
PAGE = 4096
DAMAGE = {"complementary": (4, 5, 6, 7), "shared": (3, 4, 5, 6), "identical": (0, 1, 2, 3)}


def damaged(source, pages):
    data = bytearray(source)
    for page in pages:
        data[page * PAGE + 17] ^= 1
    return data


def invoke(exe, src, seeds, digest, cap=None, *, refusal=False):
    """Use a new profile, destination and loopback invitation for every call."""
    with TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        env = dict(os.environ, HOME=str(root), APPDATA=str(root), XDG_CONFIG_HOME=str(root))
        dest = root / "fresh" / "result.bin"
        dest.parent.mkdir()
        args = (["plan-salvage-fine", dest] if cap is None
                else ["salvage-fine", dest, digest, str(cap)])
        with offer(exe, src, env) as invitation:
            run = sp.run([exe, *args, *seeds], input=invitation, env=env,
                         cwd=root, capture_output=True, timeout=120)
        if refusal or cap is None:
            require(not any(dest.parent.iterdir()), "preview or refusal wrote files")
            history = sp.run([exe, "list"], cwd=root, env=env, capture_output=True, timeout=20)
            require(history.returncode == 0 and not history.stdout.strip(), "unexpected job")
        if refusal:
            require(run.returncode != 0 and b"approved payload" in run.stderr
                    and not run.stdout.strip(), "expected a budget refusal")
            return
        require(run.returncode == 0, "CLI failed")
        result = json.loads(run.stdout, object_pairs_hook=unique)
        if cap is None:
            return result
        require(dest.is_file() and not dest.is_symlink() and dest.stat().st_size == SIZE,
                "missing or incorrect output")
        return result, sha(dest)


def check_plan(plan, digest):
    require(type(plan) is dict and type(plan.get("Received")) is int
            and 0 <= plan["Received"] <= SIZE
            and type(plan.get("MapBytes")) is int and plan["MapBytes"] > 0,
            "invalid fine preview")
    copies = plan.get("Copies")
    require(type(copies) is list and len(copies) == 2
            and all(type(n) is int and n >= 0 for n in copies)
            and sum(copies) == SIZE - plan["Received"], "invalid copy credit")
    same(plan, dict(Sum=digest, Received=plan["Received"], Reused=sum(copies),
                    Checkpoint=0, Copies=copies, MapBytes=plan["MapBytes"]),
         "unexpected preview fields")


def measure(exe, src, seeds, digest):
    donors = [sha(path) for path in seeds]
    plan = invoke(exe, src, seeds, digest)
    check_plan(plan, digest)
    limit = plan["Received"]
    refused_cap = None
    if limit:
        refused_cap = limit - 1
        invoke(exe, src, seeds, digest, refused_cap, refusal=True)
    actual, output = invoke(exe, src, seeds, digest, limit)
    same(actual, {k: plan[k] for k in ("Sum", "Received", "Reused")}, "receipt changed")
    after = [sha(path) for path in seeds]
    require(output == digest and sha(src) == digest and donors == after, "file digest mismatch")
    return dict(donors=donors, after=after, plan=plan, refused_cap=refused_cap,
                limit=limit, actual=actual, output_sha256=output)


def run(old, new, *, offsets=False):
    source = shake_256(b"LanMend join v1").digest(SIZE)
    digest = sha256(source).hexdigest()
    builds = {"old": old, "new": new}
    results = {k: dict(binary_sha256=sha(exe), cases={}) for k, exe in builds.items()}
    with TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        src, a, b = (root / n for n in ("source.bin", "a.bin", "b.bin"))
        src.write_bytes(source)
        a.write_bytes(damaged(source, DAMAGE["identical"]))
        layouts = (("aligned_", b""), ("shifted_", b"X"*37)) if offsets else (("", b""),)
        for layout, prefix in layouts:
            for label, pages in DAMAGE.items():
                b.write_bytes(prefix + damaged(source, pages))
                for order, seeds in (("ab", [a, b]), ("ba", [b, a])):
                    for key, exe in builds.items():
                        case = layout + label + "_" + order
                        results[key]["cases"][case] = measure(exe, src, seeds, digest)
    for key, exe in builds.items():
        require(sha(exe) == results[key]["binary_sha256"], "binary changed")
    return dict(schema=1, source_sha256=digest, **results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("old", type=Path)
    parser.add_argument("new", type=Path)
    parser.add_argument("--offsets", action="store_true",
                        help="compare the aligned cases with a 37-byte prefix on B")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.out.exists() or args.out.is_symlink():
        parser.error("output already exists")
    report = run(args.old.resolve(strict=True), args.new.resolve(strict=True), offsets=args.offsets)
    with args.out.open("x", encoding="utf-8", newline="\n") as f:
        print(json.dumps(report, sort_keys=True, indent=2, allow_nan=False), file=f)
    print("Build / case / file bytes / map bytes per preview")
    for build in ("old", "new"):
        for name, item in report[build]["cases"].items():
            print(build, name, item["limit"], item["plan"]["MapBytes"])
