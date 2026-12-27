"""Verify a declared comparison from a clean checkout. Python 3.10+, offline."""
import argparse
from datetime import date, datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from time import monotonic
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
CLAIM = "evidence/claim.json"
LIMIT = 180


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, encoding="utf-8").strip()


def verify_record(record, today, promote=False):
    for field in ("scope", "overlap", "difference", "baseline", "method", "unit", "limits"):
        value = record[field]
        require(isinstance(value, str) and len(value.strip()) >= 5 and
                not re.search(r"\b(TBD|TODO|FIXME)\b|待填", value, re.I), field)
    require(record["method"] != record["baseline"], "duplicate methods")
    checked = date.fromisoformat(record["checked"])
    age = (today - checked).days
    require(age >= 0 and (not promote or age <= 30), "refresh the dated comparison")
    sources = record["sources"]
    require(isinstance(sources, list) and sources, "missing prior work")
    for url in sources:
        parsed = urlsplit(url)
        require(parsed.scheme == "https" and parsed.hostname and parsed.path.strip("/")
                and parsed.username is None and not parsed.hostname.endswith(".invalid"),
                "prior work must link to a specific HTTPS source")
    inputs = record["inputs"]
    require(isinstance(inputs, dict) and inputs, "no evidence")
    for file, digest in inputs.items():
        item = (ROOT / file).resolve()
        require(item.is_relative_to(ROOT) and item.is_file(), "input outside checkout or missing")
        raw = item.read_bytes().replace(b"\r\n", b"\n")
        require(sha256(raw).hexdigest() == digest, "evidence digest mismatch for " + file)


def compare(record, result):
    expected = record["expected"]
    require(json.dumps(result, sort_keys=True, allow_nan=False) ==
            json.dumps(expected, sort_keys=True, allow_nan=False), "replay differs from expected")
    a, b = result["baseline"], result["observed"]
    require(all(type(v) is int and v >= 0 for v in (a, b)), "counts must be nonnegative integers")
    require(b < a, "no demonstrated reduction in this scenario")


def check_changes(paths, maintenance=False):
    # A production source or schema edit is treated as a possible contract change.
    def test(p):
        f = Path(p)
        return ("tests" in f.parts or f.name.startswith("test_") or
                f.stem.endswith(("_test", "_checks", "_smoke", ".test")))

    prod = {p for p in paths if not test(p) and
            (Path(p).suffix in {".py", ".go", ".js", ".ts", ".cjs", ".mjs", ".html",
                                ".json", ".jsonl", ".proto", ".sql", ".rs", ".wasm"}
             or p.startswith("evidence/"))}
    if prod and maintenance and not any(p.startswith("evidence/") or
                                        p.endswith((".json", ".jsonl", ".proto", ".sql"))
                                        for p in prod):
        require(any(test(p) for p in paths), "include a maintenance regression test")
        return
    if prod:
        require("SPEC.md" in paths, "update SPEC.md alongside the interface or measurement")
        require(CLAIM in paths and "proof_case.py" in paths, "include a measured comparison")
        require(any(test(p) for p in paths), "include a regression test")


def check_diff(base):
    require(re.fullmatch("[0-9a-f]{40}", base), "expected a full base commit")
    only_maintenance = True
    for commit in git("rev-list", "--no-merges", base + "..HEAD").splitlines():
        changed = git("diff-tree", "--no-commit-id", "-r", "--no-renames",
                      "--name-only", "-z", commit)
        subject = git("log", "-1", "--format=%s", commit)
        maintenance = subject.startswith(("fix:", "refactor:", "style:")) and not git(
            "diff-tree", "--no-commit-id", "-r", "--diff-filter=A", "--name-only", commit)
        only_maintenance = only_maintenance and maintenance
        check_changes(set(changed.split("\0")), maintenance)
    # Also inspect the net tree so conflict resolutions cannot add unreviewed code.
    changed = git("diff", "--no-renames", "--name-only", "-z", base, "HEAD")
    paths = set(changed.split("\0"))
    check_changes(paths, only_maintenance)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", help="base commit for change checks")
    parser.add_argument("--promote", action="store_true", help="require fresh sources and clean Git state")
    args = parser.parse_args()
    start = monotonic()
    if args.base:
        check_diff(args.base)
    if args.promote:
        require(not git("status", "--porcelain"), "promotion requires a clean checkout")
    record = json.loads((ROOT / CLAIM).read_bytes())
    verify_record(record, datetime.now(timezone.utc).date(), args.promote)
    # Never take a command or shell fragment from the evidence record.
    run = subprocess.run([sys.executable, "-B", "proof_case.py"], cwd=ROOT,
                         capture_output=True, text=True, timeout=LIMIT, check=False)
    require(run.returncode == 0, run.stderr[-1000:] or "replay failed")
    actual = json.loads(run.stdout)
    compare(record, actual)
    elapsed = monotonic() - start
    require(elapsed <= LIMIT, "three minute budget exceeded")
    print(record["scope"])
    print(record["baseline"], "->", record["method"])
    print(record["unit"], actual["baseline"], "->", actual["observed"])
    print(record["limits"])
    print(json.dumps(actual, sort_keys=True))
    if args.promote:
        print("Revision", git("rev-parse", "HEAD"))
    print(f"REPLAY MATCH ({elapsed:.3f}s)")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, TypeError, KeyError, OSError, subprocess.SubprocessError) as exc:
        sys.exit(f"Evidence check failed: {exc}")
