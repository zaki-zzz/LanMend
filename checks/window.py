"""Run only on the CI hosts. Request an in-process capture on a native driver."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

with tempfile.TemporaryDirectory() as root:
    env = dict(os.environ, RELAY_SMOKE="1", HOME=root, APPDATA=root, XDG_CONFIG_HOME=root)
    try:
        result = subprocess.run([str(Path(sys.argv[1]).resolve())], cwd=root, env=env,
                            capture_output=True, timeout=45)
    except subprocess.TimeoutExpired as err:
        print((err.stderr or b"").decode(errors="replace")[-1400:])
        raise
    if result.returncode or b"RELAY_WINDOW_CAPTURE_OK" not in result.stdout:
        print(result.stderr.decode(errors="replace")[-1400:])
        raise RuntimeError("native driver did not confirm a rendered frame")
    print("Nonempty native frame captured, window closed")
