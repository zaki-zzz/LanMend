"""Exercise the shipped CLI in private temporary directories on loopback."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256, shake_256
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import platform
import subprocess as sp
import sys

MIB = 1 << 20


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def checksum(data):
    return sha256(data).hexdigest()


def exercise(exe, folder, case, source, copies):
    src = folder / "input"
    src.write_bytes(source)
    seeds = [folder / f"副本 {i}.bin" for i in range(len(copies))]
    for path, data in zip(seeds, copies):
        path.write_bytes(data)
    destination = folder / "result"
    env = dict(os.environ, HOME=str(folder), APPDATA=str(folder), XDG_CONFIG_HOME=str(folder))
    options = dict(cwd=folder, env=env)
    with sp.Popen([exe, "send", src, "127.0.0.1"], stdout=sp.PIPE,
                  stderr=sp.DEVNULL, **options) as sender:
        try:
            with ThreadPoolExecutor(1) as pool:
                try:
                    code = pool.submit(sender.stdout.readline).result(timeout=45)
                except BaseException:
                    sender.kill()
                    raise
            check(code.startswith(b"127.0.0.1:") and code.count(b"#") == 2, "no invitation")

            def run(*args, refuse=False):
                r = sp.run([exe, *args], input=code, capture_output=True, timeout=100, **options)
                if refuse:
                    check(r.returncode != 0 and not r.stdout and b"approved payload" in r.stderr,
                          "stale or over-budget request accepted")
                    return
                check(r.returncode == 0, f"{case} {args[0]} failed")
                check(code.strip() not in r.stdout and b"input" not in r.stdout, "leaked path or invitation")
                return json.loads(r.stdout)

            normal = folder / "normal"
            control = run("receive", normal)
            check(normal.read_bytes() == source and control == dict(
                Sum=checksum(source), Reused=0, Received=len(source)), "bad control")
            before = set(folder.glob(".relay-*"))
            quote = run("plan-salvage", destination, *seeds)
            check(quote["Sum"] == checksum(source) and
                  len(quote["Copies"]) == len(seeds) and min(quote["Copies"]) >= 0 and
                  quote["Checkpoint"] == 0 and sum(quote["Copies"]) == quote["Reused"] and
                  quote["Received"] + quote["Reused"] == len(source), "bad quote")
            cap = quote["Received"]
            run("salvage", destination, "0"*64, str(len(source)), *seeds, refuse=True)
            if cap:
                run("salvage", destination, quote["Sum"], str(cap-1), *seeds, refuse=True)
            check(not destination.exists() and set(folder.glob(".relay-*")) == before,
                  "preview or refusal changed the checkpoint")
            result = run("salvage", destination, quote["Sum"], str(cap), *seeds)
            check(result == {k: quote[k] for k in result} and result["Received"] == cap and
                  result["Sum"] == checksum(destination.read_bytes()) == checksum(source),
                  "wrong saved bytes")
            check(all(p.read_bytes() == data for p, data in zip(seeds, copies)), "donor changed")
            return dict(case=case, bytes=len(source), seeds=list(map(checksum, copies)),
                        control=control, plan=quote, actual=result)
        finally:
            if sender.poll() is None:
                sender.kill()
            sender.wait(timeout=15)


def main(executable):
    base = shake_256(b"LanMend multi-source v1").digest(16*MIB)
    damaged = bytearray(base)
    damaged[6*MIB] ^= 1
    cases = [
        ("insert-first", b"!" + base, [base]),
        ("one-bit", base, [bytes(damaged)]),
        ("overlap", base, [base[:12*MIB], base[8*MIB:]]),
        ("shifted-pair", base, [b"!" + base[:10*MIB], base[7*MIB:] + b"?"]),
        ("no-match", base, [bytes(len(base))]),
        ("repeated", bytes(len(base)), [bytes(len(base)//2)]),
    ]
    rows = []
    for case, source, seeds in cases:
        with TemporaryDirectory() as temp:
            rows.append(exercise(executable, Path(temp), case, source, seeds))
    check(rows[0]["actual"]["Received"] < MIB, "missed shifted bytes")
    check(rows[1]["actual"]["Received"] <= MIB, "missed intact chunks")
    check(rows[2]["plan"]["Copies"] == [12*MIB, 4*MIB], "overlap double count")
    check(all(n > 0 for n in rows[3]["plan"]["Copies"]), "did not use both seeds")
    check(rows[4]["actual"]["Received"] == len(base), "unexpected match")
    check(rows[5]["actual"]["Received"] == 0, "repeated data")
    return dict(platform=platform.system(), binary_sha256=checksum(executable.read_bytes()), rows=rows)


if __name__ == "__main__":
    print(json.dumps(main(Path(sys.argv[1]).resolve(strict=True)), indent=2))
