"""Windows host and disposable Ubuntu WSL2 guest. No invitation or paths in output."""
from contextlib import contextmanager, nullcontext
import hashlib
import uuid
import io
import ipaddress
import json
import os
from pathlib import Path
import platform
import re
import subprocess as sp
import sys
from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
import tarfile
import urllib.request
import zipfile

from version_boundary import digest, require, EXPECTED, HALF

ROOT = Path(__file__).resolve().parents[1]
RELEASE = "v0.1.0-beta.4"
ARCHIVES = {
    "windows-amd64.zip": "01b88b559ba1780e2d0f9e62e7094ee5255a4a86f570d3cc28071795b0c3789a",
    "linux-amd64.tar.gz": "a01edb6fcb0a3224d26dce7d5465a9aee7ed9c4da093edce42761cf350bdedaa",
}
EDITED = "1f077e1fc588072bcae35229b94eab739f517c5229c985d631fc4124f24d65ee"
GUEST = "/root/interop"
WSL = ["wsl.exe", "-d", os.getenv("WSLLAB", ""), "-u", "root", "--exec"]


def unpack(folder, archive, local=None):
    name = "LanMend-"+archive
    if local:
        data = (local/name).read_bytes()
    else:
        url = "https://github.com/zaki-zzz/LanMend/releases/download/"+RELEASE+"/"+name
        with urllib.request.urlopen(url, timeout=100) as stream:
            data = stream.read()
    require(hashlib.sha256(data).hexdigest() == ARCHIVES[archive], "unexpected archive")
    if name.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            binary = z.read("Relay.exe")
        path = folder/"Relay.exe"
    else:
        with tarfile.open(fileobj=io.BytesIO(data)) as z:
            binary = z.extractfile("relay").read()
        path = folder/"relay"
    path.write_bytes(binary)
    return path


def guest(*args):
    return sp.check_output(WSL+list(args), timeout=60).decode().strip()


def stop(proc, guest_side):
    if guest_side:
        if not proc.stdin.closed:
            proc.stdin.write(b"x\n")
            proc.stdin.close()
    else:
        proc.kill()
    proc.wait(timeout=15)


@contextmanager
def guest_access(program, host, invite, probes):
    """Limit an inbound test to this process image, guest and socket on hosted CI."""
    require(os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted" and
            os.environ.get("GITHUB_ACTIONS") == "true" and
            os.environ.get("LANMEND_PAIR_CI") == "1", "hosted CI only")
    addr, port = invite.split(b"#", 1)[0].decode().rsplit(":", 1)
    peer = json.loads(guest("ip", "-j", "route", "get", host))[0]["prefsrc"]
    require(addr == host and 1024 <= int(port) <= 65535 and host != peer, "bad endpoint")
    for ip in (host, peer):
        a = ipaddress.IPv4Address(ip)
        require(a.is_private and not a.is_loopback and not a.is_unspecified, "expected private VM")
    probe = ("import socket,sys; s=socket.socket(); s.settimeout(5); "
             "print(s.connect_ex((sys.argv[1],int(sys.argv[2]))))")

    def measure(label):
        sample[label] = int(guest("python3", "-c", probe, host, port))
        print("Guest TCP", label, sample[label], flush=True)
        return sample[label]

    sample = {}
    probes.append(sample)
    if measure("default") == 0:
        yield
        return

    env = dict(os.environ, PAIR_EXE=str(program.resolve()), PAIR_IP=host, PAIR_PORT=port,
               PAIR_GUEST=peer, PAIR_RULE="LanMend-Test-"+uuid.uuid4().hex)

    def policy(script):
        sp.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                "$ErrorActionPreference='Stop'; " + script], env=env, check=True, timeout=50)

    try:
        policy("New-NetFirewallRule -Name $env:PAIR_RULE -DisplayName $env:PAIR_RULE "
               "-Direction Inbound -Action Allow -Program $env:PAIR_EXE -Protocol TCP "
               "-LocalAddress $env:PAIR_IP -LocalPort $env:PAIR_PORT "
               "-RemoteAddress $env:PAIR_GUEST | Out-Null")
        require(measure("scoped") == 0, "guest TCP still unreachable")
        yield
    finally:
        policy("Remove-NetFirewallRule -Name $env:PAIR_RULE; "
               "if (Get-NetFirewallRule -Name $env:PAIR_RULE -ErrorAction SilentlyContinue) "
               "{ throw 'temporary rule still present' }")
        sample["removed"] = True
        if len(probes) == 1:
            measure("afterRemoval")


def interrupt(proc, guest_side, receiver, invite, target, env):
    with sp.Popen([*receiver, "receive", target], stdin=sp.PIPE, env=env,
                  stdout=sp.DEVNULL, stderr=sp.PIPE) as client:
        try:
            client.stdin.write(invite)
            client.stdin.close()
            for line in client.stderr:
                fields = line.split()
                if len(fields) == 2 and fields[0].isdigit() and int(fields[0]) >= HALF:
                    stop(proc, guest_side)
                    require(client.wait(timeout=65) != 0, "transfer finished before stop")
                    if receiver[0] == "wsl.exe":
                        guest("test", "!", "-e", target)
                    else:
                        require(not target.exists(), "incomplete output published")
                    return int(fields[0])
            raise ValueError("no checkpoint reached")
        finally:
            if client.poll() is None:
                client.kill()


def one(sender, receiver, src, target, address, method, env, probes):
    # A Linux wrapper holds the sender until its stdin closes, so stopping
    # wsl.exe is never mistaken for stopping the guest-side application.
    if sender[0] == "wsl.exe":
        wrapper = ("import sys,subprocess as sp; "
                   "p=sp.Popen(sys.argv[1:],stdin=sp.DEVNULL); "
                   "sys.stdin.buffer.read(1); p.kill(); p.wait()")
        sender = WSL+["python3", "-c", wrapper, sender[-1]]
    with sp.Popen([*sender, "send", src, address], env=env, stdin=sp.PIPE,
                  stdout=sp.PIPE, stderr=sp.DEVNULL) as proc:
        try:
            with ThreadPoolExecutor(1) as pool:
                read = pool.submit(proc.stdout.readline)
                try:
                    invite = read.result(timeout=60)
                except TimeoutError:
                    proc.stdin.close()
                    proc.kill()
                    raise
            require(invite.count(b"#") == 2, "sender did not start")
            access = (guest_access(sender[0], address, invite, probes)
                      if receiver[0] == "wsl.exe" else nullcontext())
            with access:
                if method == "interrupt":
                    return interrupt(proc, sender[0] == "wsl.exe", receiver, invite, target, env)
                result = sp.run([*receiver, method, target], input=invite, env=env,
                                capture_output=True, timeout=145)
                if result.returncode:
                    categories = [k for k in ("timeout", "refused", "permission denied", "invalid invitation",
                                  "local IP required", "choose an unused destination", "database", "trial")
                                  if k.encode() in result.stderr.lower()]
                    raise ValueError(("receiver", method, result.returncode, categories))
                return json.loads(result.stdout)
        finally:
            if proc.poll() is None:
                stop(proc, sender[0] == "wsl.exe")


def trial(folder, windows, origin, ip):
    source = folder/"sample-256MiB.bin"
    target = folder/"copy"
    linux = WSL+[GUEST+"/relay"]
    guest_send = origin == "Ubuntu"
    guest_receive = origin == "Windows"
    sender, src = (linux, GUEST+"/sample") if guest_send else ([windows], source)
    receiver, dst = (linux, GUEST+"/copy") if guest_receive else ([windows], target)
    env = dict(os.environ, APPDATA=str(folder), HOME=str(folder))
    probes = []

    def install():
        if guest_send:
            guest("cp", guest("wslpath", "-a", str(source)), src)
            require(guest("sha256sum", src).split()[0] == digest(source), "source copy")

    def transfer(mode):
        return one(sender, receiver, src, dst, ip, mode, env, probes)

    def check(path, expected):
        got = guest("sha256sum", path).split()[0] if guest_receive else digest(path)
        require(got == expected, "receiver hash mismatch")

    install()
    pause = transfer("trial-pause")
    require(pause == {"state":"paused", "bytes":HALF}, "pause")
    if guest_receive:
        guest("test", "!", "-e", dst)
    else:
        require(not target.exists(), "paused file visible")
    rows = []
    saved = GUEST+"/edited" if guest_receive else folder/"edited"
    for mode, expected, reuse in [("resume-updated", EDITED, HALF-(4 << 20)),
                                   ("resume", EXPECTED, HALF)]:
        with source.open("r+b") as f:
            b = f.read(1)[0]
            f.seek(0)
            f.write(bytes([b ^ 1]))
        require(digest(source) == expected, "input digest")
        install()
        receipt = transfer(mode)
        require(receipt == dict(Sum=expected, Reused=reuse, Received=2*HALF-reuse), "receipt")
        check(dst, expected)
        if mode == "resume-updated":
            if guest_receive:
                guest("mv", dst, saved)
            else:
                target.rename(saved)
        rows.append(receipt)
    check(saved, EDITED)
    result = dict(edit=rows[0], restore=rows[1])
    interrupted = GUEST+"/interrupted" if guest_receive else folder/"interrupted"
    observed = one(sender, receiver, src, interrupted, ip, "interrupt", env, probes)
    restored = one(sender, receiver, src, interrupted, ip, "resume", env, probes)
    require(restored["Sum"] == EXPECTED and observed <= restored["Reused"] < 2*HALF
            and restored["Reused"]+restored["Received"] == 2*HALF, "invalid recovery")
    check(interrupted, EXPECTED)
    result.update(stopRequestedAfter=observed, recovery=restored)
    if guest_receive:
        result["tcp"] = probes
    return result


def main():
    local = len(sys.argv) == 3 and sys.argv[1] == "--local"
    if not local:
        require(os.getenv("GITHUB_ACTIONS") == "true" and
                re.fullmatch(r"LanMend-\d+-\d+", WSL[2]), "requires disposable CI guest")
    with TemporaryDirectory(dir=Path.cwd()) as tmp:
        folder = Path(tmp)
        archive = Path(sys.argv[2]) if local else None
        win = unpack(folder, "windows-amd64.zip", archive)
        lin = unpack(folder, "linux-amd64.tar.gz", archive)
        sp.run([sys.executable, ROOT/"make_sample.py"], cwd=folder, check=True, timeout=60)
        results = dict(release=RELEASE, windows=digest(win), linux=digest(lin),
                       host=platform.version(), transfers={})
        if local:
            results["transfers"]["loopback"] = trial(folder, win, "loopback", "127.0.0.1")
            print(json.dumps(results))
            return
        guest("mkdir", "-m", "700", GUEST)
        guest("install", "-m", "700", guest("wslpath", "-a", str(lin)), GUEST+"/relay")
        require(guest("sha256sum", GUEST+"/relay").split()[0] == digest(lin), "guest binary")
        results["kernel"] = guest("uname", "-r")
        require("wsl2" in results["kernel"].lower(), "expected WSL2 kernel")
        route = json.loads(guest("ip", "-j", "route", "show", "default"))[0]
        host = route["gateway"]
        addr = json.loads(guest("ip", "-j", "route", "get", host))[0]["prefsrc"]
        for origin, address in [("Ubuntu", addr), ("Windows", host)]:
            require(ipaddress.ip_address(address).is_private and
                    not ipaddress.ip_address(address).is_loopback, "expected private VM network")
            print("Sender:", origin, flush=True)
            rows = trial(folder, win, origin, address)
            results["transfers"][origin] = rows
            Path("interop.json").write_bytes((json.dumps(results, indent=2)+"\n").encode())
            print(rows, flush=True)
        require(all("recovery" in results["transfers"][key] for key in ("Ubuntu", "Windows")),
                "both directions required")


if __name__ == "__main__":
    main()
