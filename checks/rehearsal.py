"""Fresh processes, isolated settings, synthetic files only. Never log an invitation."""
import hashlib
import json
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile

HALF = 128 * 1024**2
EXPECTED = "47b7e72e1dcc958d4c92fc644c7518abe064b2c468a140a01af688792f44eda5"


def run(executable, root):
    env = dict(os.environ, HOME=str(root), APPDATA=str(root), XDG_CONFIG_HOME=str(root))
    dst = root / "trial.bin"
    sample = root / "sample-256MiB.bin"
    generator = Path(__file__).resolve().parents[1] / "make_sample.py"
    sp.run([sys.executable, str(generator)], cwd=root, check=True, timeout=45)

    def attempt(mode, source, ok=True):
        with sp.Popen([executable, "send", source, "127.0.0.1"], env=env,
                      cwd=root, stdout=sp.PIPE, stderr=sp.PIPE) as sender:
            try:
                invitation = sender.stdout.readline()
                if invitation.count(b"#") != 2:
                    raise RuntimeError("sender failed to start")
                received = sp.run([executable, mode, dst], cwd=root, env=env,
                                  input=invitation, capture_output=True, timeout=100)
                if (received.returncode == 0) != ok:
                    raise RuntimeError("unexpected result for " + mode)
                if ok:
                    return json.loads(received.stdout)
                assert b"trial pause requires" in received.stderr
            finally:
                if sender.poll() is None:
                    sender.kill()
                sender.wait(timeout=10)

    def record():
        data = sp.check_output([executable, "list"], env=env, cwd=root, timeout=15)
        return next(r for r in map(json.loads, data.splitlines()) if Path(r["path"]) == dst)

    # A same-size but different source must never trigger the guide pause.
    with sample.open("r+b") as f:
        f.write(b"x")
    attempt("trial-pause", sample, ok=False)
    assert not dst.exists() and not list(root.glob(".relay-*"))
    with sample.open("r+b") as f:
        f.write(bytes(1))
    result = attempt("trial-pause", sample)
    assert result == {"state": "paused", "bytes": HALF}
    assert not dst.exists()
    job = record()
    assert (job["state"], job["bytes"], job["total"]) == ("paused", HALF, HALF*2)
    resumed = attempt("resume", sample)
    assert (resumed["Reused"], resumed["Received"]) == (HALF, HALF)
    assert record()["state"] == "verified"
    h = hashlib.sha256()
    with dst.open("rb") as f:
        for block in iter(lambda: f.read(1024**2), b""):
            h.update(block)
    assert h.hexdigest() == EXPECTED == resumed["Sum"]
    print("Sample-only pause, restart, history, 128 MiB reused and 128 MiB received OK")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        run(str(Path(sys.argv[1]).resolve()), Path(folder))
