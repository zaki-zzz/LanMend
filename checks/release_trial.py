"""Run one archive on a Linux host with zsync and the fine CLI."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import join_trial, join_zsync, release_ranges
    import release_design as design
    from anchor_trial import compact
else:
    from . import join_trial, join_zsync, release_ranges
    from . import release_design as design
    from .anchor_trial import compact


def measure(cli, raw, pair, order, fixture, pattern):
    target = fixture["source"]
    donors = fixture["donors"][pattern]
    if order == "ba":
        donors = donors[::-1]
    with TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        src = root / "fixture.bin"
        src.write_bytes(raw)
        files = {k: root / k for k in pair}
        for k, data in pair.items():
            files[k].write_bytes(data)
        sizes = {k: len(data) for k, data in pair.items()}
        seeds = [files[k] for k in order]
        design.require(join_trial.sha(src) == target and
                       [join_trial.sha(p) for p in seeds] == donors, "fixture drift")
        lan = join_trial.measure(cli, src, seeds, target)
        design.require(lan["donors"] == lan["after"] == donors, "CLI donor mismatch")
        row = dict(donors=donors, cli=compact(lan))
        for block in (4096, 1024):
            cwd = root / str(block)
            cwd.mkdir()
            result = release_ranges.measure(src, cwd, files, order, sizes, target, block=block)
            design.require(result.pop("donors") == result.pop("after") == donors, "zsync donor mismatch")
            row[str(block)] = result
        return row


def run(cli, archives, platform):
    build = join_trial.sha(cli)
    version = join_zsync.command(None, "dpkg-query", "-W", "-f=${Version}", "zsync").decode("ascii")
    fixture = design.load()[platform]
    raw = design.source(archives, platform)
    cases = {}
    for pattern in design.PATTERNS:
        pair = design.copies(raw, pattern)
        for order in ("ab", "ba"):
            key = pattern + "-" + order
            r = cases[key] = measure(cli, raw, pair, order, fixture, pattern)
            print(key, "file bytes", r["cli"][0], r["4096"]["payload"], r["1024"]["payload"],
                  "4 KiB intervals", r["4096"]["ranges"], flush=True)
    design.require(build == join_trial.sha(cli), "binary changed")
    return dict(schema=1, platform=platform, build=build, zsync=version,
                archive=fixture["archive"], source=fixture["source"], cases=cases)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cli", type=Path)
    parser.add_argument("archives", type=Path)
    parser.add_argument("platform", choices=sorted(design.ASSETS))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists() or args.out.is_symlink():
        parser.error("provide a fresh output path")
    report = run(args.cli.resolve(strict=True), args.archives, args.platform)
    with args.out.open("x", encoding="utf8", newline="\n") as out:
        print(json.dumps(report, sort_keys=True, separators=(",", ":")), file=out)
