"""Linux same-donor rsync controls for the ordinary vs fine loopback trial.

Only the local delta block-size option varies. Each invocation has a new,
empty destination. The alternate directory holds a single same-name file.
Literal and matched bytes describe file contents, not transport traffic.
"""
import argparse
import json
from pathlib import Path
import platform
import re
import sys
from tempfile import TemporaryDirectory

if __package__:
    from . import orphan_rsync as control, page_trial
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import orphan_rsync as control
    import page_trial


BLOCKS = ("default", "4096", "1024")


def measure(src, donor, before, block):
    if src.name != donor.name or src.parent == donor.parent or block not in BLOCKS:
        raise ValueError("invalid alternate basis or block option")
    if control.digest(src) != control.SOURCE or control.digest(donor) != before:
        raise ValueError("unexpected input before rsync")
    extra = [] if block == "default" else ["--block-size=" + block]
    with TemporaryDirectory(dir=src.parent.parent) as directory:
        dst = Path(directory)
        stats = control.rsync("--stats", "--no-whole-file", "--ignore-times", *extra,
                              "--copy-dest=" + str(donor.parent), "--", src, dst)
        literal, matched = control.counts(stats)
        output = control.digest(dst / src.name)
        after = control.digest(donor)
        if output != control.SOURCE or after != before or control.digest(src) != control.SOURCE:
            raise ValueError("output differs or an input changed")
    return dict(literal=literal, matched=matched, after_sha256=after, output_sha256=output)


def run():
    if platform.system() != "Linux":
        raise ValueError("Linux rsync required")
    version = re.match(r"rsync\s+version\s+([0-9]+\.[0-9]+\.[0-9]+)\b",
                       control.rsync("--version"))
    if not version:
        raise ValueError("unknown rsync version")
    reference = page_trial.replay.read(Path(__file__).with_name("orphan-reference.json"))
    prior = reference["rsync"]
    if prior["source_sha256"] != control.SOURCE or prior["donor_sha256"] != reference["origin"]["donor_sha256"]:
        raise ValueError("wrong historical reference")
    cases = {}
    with TemporaryDirectory() as folder:
        root = Path(folder).resolve()
        src, fixed, swapped = (root / kind / "donor.bin" for kind in ("source", "fixed", "swapped"))
        for file in (src, fixed, swapped):
            file.parent.mkdir()
        control.generate(src)
        page_trial.donors(src, fixed, swapped, reference["origin"])
        for name, donor in (("fixed", fixed), ("swapped", swapped)):
            before = control.digest(donor)
            runs = {block: measure(src, donor, before, block) for block in BLOCKS}
            cases[name] = dict(donor_sha256=before, runs=runs)
    default = cases["fixed"]["runs"]["default"]
    matches = all(default[k] == prior[k] for k in ("literal", "matched"))
    return dict(schema="lanmend-page-rsync/1", os="linux", version=version[1],
                source_sha256=control.SOURCE, cases=cases, reference_match=matches)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.out.exists() or args.out.is_symlink():
        parser.error("output already exists")
    report = run()
    with args.out.open("x", encoding="utf-8", newline="\n") as f:
        print(json.dumps(report, sort_keys=True, indent=2, allow_nan=False), file=f)
    print("Case / block option / literal bytes / matched bytes")
    for name, case in report["cases"].items():
        for option, row in case["runs"].items():
            print(name, option, row["literal"], row["matched"])
    print("Fixed default counts match the historical Linux control:", report["reference_match"])


if __name__ == "__main__":
    main()
