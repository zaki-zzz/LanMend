"""Change the registered scratch between two processes. Use disposable files only."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import subprocess as sp
import sys

from assembly import MIB, SIZE, interrupt, sha


def check(exe, case):
    with TemporaryDirectory(dir=Path.cwd()) as tmp:
        root = Path(tmp)
        src, dst, kept = (root / s for s in ("source", "output", "keep"))
        env = dict(os.environ, HOME=tmp, XDG_CONFIG_HOME=tmp, APPDATA=tmp)
        with src.open("wb") as f:
            for i in range(SIZE // MIB):
                f.write(bytes([i]) * MIB)
        with sp.Popen([exe, "send", src, "127.0.0.1"], env=env, stdout=sp.PIPE) as sender:
            try:
                code = sender.stdout.readline()
                cut = interrupt(exe, dst, env, code, set())
                partial, = root.glob(".relay-*/assemble-*")
                before = sha(partial)
                if case == "replacement":
                    partial.rename(kept)
                    partial.write_bytes(b"unrelated")
                elif case == "hardlink":
                    os.link(partial, kept)
                result = sp.run([exe, "resume", dst], input=code, capture_output=True,
                                env=env, timeout=50, check=True)
            finally:
                sender.kill()
        receipt = json.loads(result.stdout)
        if receipt != dict(Sum=sha(src), Received=0, Reused=SIZE) or sha(dst) != sha(src):
            raise RuntimeError("final file or receipt mismatch")
        if case == "owned":
            if partial.exists() or list(root.glob(".relay-*")):
                raise RuntimeError("scratch not reclaimed")
        else:
            if sha(kept) != before:
                raise RuntimeError("saved partial changed")
            if case == "replacement" and partial.read_bytes() != b"unrelated":
                raise RuntimeError("replacement changed")
            if case == "hardlink" and not partial.samefile(kept):
                raise RuntimeError("shared scratch changed")
        return dict(case=case, partial_bytes=cut, preserved=partial.exists(), receipt=receipt)


if __name__ == "__main__":
    exe = Path(sys.argv[1]).resolve()
    print(json.dumps(dict(binary_sha256=sha(exe), cases=[
        check(exe, case) for case in ("owned", "replacement", "hardlink")
    ])))
