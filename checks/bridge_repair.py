"""Compare the released desktop sender with the offline JS repair engine.

Run python checks/bridge_repair.py PATH_TO_BETA6 with Node 22+ on PATH.
The only network traffic is a manifest request to this test's loopback sender.
"""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from http.client import HTTPSConnection
import json
import os
from pathlib import Path
import ssl
import subprocess as sp
import sys
from tempfile import TemporaryDirectory


BLOCK = 4 << 20
CORE = Path(__file__).resolve().parents[1] / "repair" / "core.js"


def manifest_from(code):
    endpoint, fingerprint, key = code.decode("ascii").strip().split("#")
    host, port = endpoint.split(":")
    if host != "127.0.0.1" or not 1 <= int(port) <= 65535 or len(key) < 20:
        raise ValueError("invalid loopback invitation")
    # The invitation pins a per-session self-signed leaf, as in engine.go.
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.minimum_version = ssl.TLSVersion.TLSv1_3
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    conn = HTTPSConnection(host, int(port), context=context, timeout=15)
    try:
        conn.connect()
        conn.auto_open = False
        if sha256(conn.sock.getpeercert(binary_form=True)).hexdigest() != fingerprint:
            raise ValueError("sender certificate mismatch")
        conn.request("GET", "/manifest", headers={"Authorization": "Bearer " + key})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError("manifest unavailable")
        return json.loads(response.read(4096))
    finally:
        conn.close()


def desktop(executable, sample):
    root = sample.parent
    env = dict(os.environ, HOME=str(root), APPDATA=str(root), XDG_CONFIG_HOME=str(root))
    with sp.Popen([executable, "send", sample, "127.0.0.1"], cwd=root, env=env,
                  stdout=sp.PIPE, stderr=sp.DEVNULL) as sender, ThreadPoolExecutor(1) as pool:
        try:
            return manifest_from(pool.submit(sender.stdout.readline).result(timeout=45))
        finally:
            if sender.poll() is None:
                sender.kill()
            sender.wait(timeout=10)


CHECK = r"""
const fs = require("node:fs");
const assert = require("node:assert/strict");
const {createHash} = require("node:crypto");
require(process.argv[1]);
const {scan, inspect, createPatch, assemble} = globalThis.LanRepair;
const manifest = JSON.parse(fs.readFileSync(0, "utf8"));
const original = fs.readFileSync("sample.bin");
const source = new File([original], "original.bin");
const block = 4 * 1024 * 1024;

async function recover(shared) {
  // A needs block 0 from B. B needs block 2 from A. Both lack shared.
  const copies = [0, 2].map(index => {
    const damaged = Buffer.from(original);
    damaged[index * block] ^= 1;
    damaged[shared * block + 64] ^= 1;
    return new File([damaged], "copy-" + index + ".bin");
  });
  const {missing} = await inspect(manifest, copies);
  assert.deepEqual(missing, [shared]);
  const {Size, Sum} = manifest;
  const patch = await createPatch(source, {Size, Sum, Indices: missing});
  const expected = original.subarray(shared * block, (shared + 1) * block);
  assert.equal(patch.size, expected.length);
  assert.deepEqual(Buffer.from(await patch.arrayBuffer()), expected);
  const restored = await assemble(manifest, copies, patch);
  const bytes = Buffer.from(await restored.arrayBuffer());
  assert.equal(createHash("sha256").update(bytes).digest("hex"), Sum);
  assert.deepEqual(bytes, original);
}

(async () => {
  process.exitCode = 2;
  assert.deepEqual(await scan(source), manifest);
  process.exitCode = 3;
  await recover(1);
  process.exitCode = 4;
  await recover(3);
  process.exitCode = 0;
})().catch(() => { if (!process.exitCode) process.exitCode = 1; });
"""


def check(executable, root):
    # Recreate the web demo independently of JS, using the 251-byte period
    # within each block. The last piece has only 117 bytes.
    def part(i, n):
        period = bytes((((i * BLOCK + j) % 251) * 17 + i * 41 + 11) % 256 for j in range(251))
        return (period * (n // 251 + 1))[:n]
    data = b"".join(part(i, BLOCK if i < 3 else 117) for i in range(4))
    sample = root / "sample.bin"
    sample.write_bytes(data)
    manifest = desktop(executable, sample)
    expected = {"Size": len(data), "Sum": sha256(data).hexdigest(),
                "Blocks": [sha256(data[i:i+BLOCK]).hexdigest() for i in range(0, len(data), BLOCK)]}
    if manifest != expected:
        raise SystemExit("Desktop manifest differs from the Python reference")
    reported = json.loads(Path(__file__).with_name("repair-reference.json").read_bytes())
    if manifest != reported["manifest"]:
        raise SystemExit("Desktop manifest differs from the Linux reference")
    result = sp.run(["node", "-e", CHECK, str(CORE)], cwd=root,
                    input=json.dumps(manifest).encode(), capture_output=True, timeout=90)
    if result.returncode:
        stages = {2: "JS manifest", 3: "full block", 4: "short final block"}
        raise SystemExit("Repair bridge failed at " + stages.get(result.returncode, "Node setup"))
    print("Desktop, Python and JS agree on 12 MiB + 117 bytes, four blocks.")
    print("Demo SHA-256", manifest["Sum"])
    print("Recovered both copies' shared gap with 4194304 or 117 patch bytes. SHA-256 and bytes match.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    try:
        with TemporaryDirectory() as temp:
            check(Path(sys.argv[1]).resolve(strict=True), Path(temp).resolve())
    except Exception as exc:
        # Keep private invitations and local paths out of diagnostics.
        raise SystemExit("Repair bridge error: " + type(exc).__name__) from None
