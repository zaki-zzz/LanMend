"""Run the three local reconstruction models on the original BASIS.md inputs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
SIZE = 256 << 20


def checksum(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for buf in iter(lambda:f.read(1 << 20), b""):
            h.update(buf)
    return h.hexdigest()


def flip(path, pos):
    with path.open("r+b") as f:
        f.seek(pos)
        value = f.read(1)[0]
        f.seek(pos)
        f.write(bytes([value ^ 1]))


def run(folder):
    env = dict(os.environ, GOPROXY="off", GOTOOLCHAIN="local")
    tool = folder / ("compare.exe" if os.name == "nt" else "compare")
    subprocess.run(["go","build","-o",str(tool),"."], cwd=ROOT, env=env, check=True)
    old = json.loads((ROOT.parent/"rsync-basis.json").read_bytes())["rows"]
    report = dict(platform=platform.system(), arch=platform.machine(),
                  go=subprocess.check_output(["go","version"], env=env, text=True).strip(), rows=[])
    for fixture in ("demo","random"):
        src = folder/"sample-256MiB.bin"
        basis = folder/"prefix"
        if fixture == "demo":
            subprocess.run([sys.executable, str(ROOT.parents[1]/"make_sample.py")],
                           cwd=folder,stdout=subprocess.DEVNULL,check=True)
        else:
            rng = random.Random(1019)
            with src.open("wb") as f:
                for _ in range(256):
                    f.write(rng.randbytes(1 << 20))
        with src.open("rb") as src_file, basis.open("wb") as out:
            for _ in range(128):
                out.write(src_file.read(1 << 20))
        initial = checksum(src)
        saved = checksum(basis)
        for pos in (0, SIZE-1):
            expected, = [r for r in old if r["fixture"] == fixture and
                         r["offset"] == pos and r["policy"] == "partial"]
            flip(src,pos)
            row = json.loads(subprocess.check_output([str(tool),"-source",str(src),
                                                       "-basis",str(basis)]))
            if (initial != expected["initial"] or row["source_sha256"] != expected["changed"]
                    or row["basis_sha256"] != saved):
                raise ValueError("fixture drift")
            row.update(case=fixture, offset=pos)
            report["rows"].append(row)
            print(fixture, pos, [r["literal_file_bytes"] for r in row["results"]], flush=True)
            flip(src,pos)
        if checksum(src) != initial or checksum(basis) != saved:
            raise ValueError("changed original or basis")
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path, help="a new receipt path")
    args = p.parse_args()
    if args.output.exists():
        p.error("use a fresh output path")
    with TemporaryDirectory(dir=args.output.absolute().parent) as temp:
        result = run(Path(temp))
    with args.output.open("x",encoding="utf8",newline="\n") as f:
        json.dump(result,f,indent=2)
        f.write("\n")
