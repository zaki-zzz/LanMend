"""Run the pinned CLI in two disposable Linux VMs. No host networking."""
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from restart_checks import BINARY, SAMPLE, BLOCK, SIZE, require, verify


def digest(path):
    h = sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def qmp(control, op, **args):
    control.write(json.dumps(dict(execute=op, arguments=args)).encode()+b"\r\n")
    while True:
        response = json.loads(control.readline())
        if "return" in response:
            return
        require("event" in response, "QMP failed: " + op)


def deadline(*args):
    raise TimeoutError("boot or transfer stalled")


@contextmanager
def guest(case, sender):
    role = "sender" if sender else "receiver"
    disk = "sample-256MiB.bin" if sender else case+".img"
    mode = "on" if sender else "off"
    addr = "01" if sender else "02"
    monitor = case+"-"+role+".sock"
    kvm = os.access("/dev/kvm", os.R_OK | os.W_OK)
    args = [
        "qemu-system-x86_64", "-nodefaults", "-no-user-config", "-no-reboot",
        "-accel", "kvm" if kvm else "tcg", "-cpu", "host" if kvm else "max",
        "-display", "none", "-monitor", "none", "-serial", "stdio",
        "-smp", "2", "-m", "1024", "-kernel", "vmlinuz", "-initrd", "init.gz",
        "-append", f"console=ttyS0 quiet loglevel=2 panic=1 role={role}",
        "-drive", f"file={disk},if=virtio,format=raw,cache=none,readonly={mode}",
        "-device", "virtio-rng-pci",
        "-netdev", f"stream,id=lan,server={mode},addr.type=unix,addr.path={case}.wire",
        "-device", f"virtio-net-pci,id=nic0,netdev=lan,mac=52:54:00:01:10:{addr}",
        "-qmp", f"unix:{monitor},server=on,wait=off"]
    print(case, role, "KVM" if kvm else "TCG", flush=True)
    with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        try:
            with socket.socket(socket.AF_UNIX) as sock:
                sock.settimeout(10)
                for _ in range(200):
                    require(proc.poll() is None, "guest failed to start")
                    try:
                        sock.connect(monitor)
                        break
                    except (FileNotFoundError, ConnectionRefusedError):
                        time.sleep(0.05)
                with sock.makefile("rwb", buffering=0) as control:
                    require("QMP" in json.loads(control.readline()), "missing QMP greeting")
                    qmp(control,"qmp_capabilities")
                    yield proc, control
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


def read(proc, pattern):
    # Neither raw consoles nor invitations may enter the CI log.
    for _ in range(512):
        data = proc.stdout.readline(2048)
        require(data, "guest ended while waiting for " + pattern)
        line = data.decode("ascii", "replace").strip()
        if re.fullmatch(r"LM ERROR [a-z]+", line):
            raise RuntimeError(line)
        if re.fullmatch(pattern,line):
            return line
    raise RuntimeError("missing guest event " + pattern)


def send(proc, text):
    proc.stdin.write((text+"\n").encode("ascii"))
    proc.stdin.flush()


def trial(case, report, change=None, trigger=None):
    base = "cut.img" if case in ("resume","damaged") else "blank.img"
    target = case+".img"
    subprocess.run(["cp","--reflink=auto","--sparse=always",base,target],check=True)
    require(digest(base)==digest(target),"scratch copy mismatch")
    signal.alarm(300)
    with guest(case, True) as (server,_), guest(case, False) as (client,monitor):
        for proc in server,client:
            report["boots"].append(read(proc,r"LM BOOT [0-9a-f]{64}").split()[2])
            require(read(proc,r"LM BINARY [0-9a-f]{64}").split()[2] == BINARY, "wrong guest binary")
        print("separate kernels ready",flush=True)
        send(client,change if change is not None else "none")
        blocks = {}
        while True:
            line = read(client,r"LM (READY|BLOCK [0-9]+ [0-9a-f]{64})")
            if line == "LM READY":
                break
            _,_,index,value = line.split()
            require(index not in blocks,"ambiguous block")
            blocks[index]=value
        print("saved blocks",len(blocks),flush=True)
        require(read(server,r"LM SOURCE [0-9a-f]{64}").split()[2]==SAMPLE,"unexpected guest source")
        code = read(server,r"192\.168\.87\.1:[0-9]{1,5}#[0-9a-f]{64}#[A-Za-z0-9_-]{20,256}")
        send(client,"resume" if case in ("resume","damaged") else "receive")
        send(client,code)
        if case=="cut":
            require(not blocks,"initial checkpoint")
            while True:
                done,total = map(int,read(client,r"[0-9]+ [0-9]+").split())
                require(total==SIZE and done<SIZE,"missed the transfer")
                if done >= trigger:
                    break
            qmp(monitor,"set_link",name="nic0",up=False)
            read(client,"LM DOWN")
            require(server.poll() is None, "sender terminated")
            report.update(progress=done,carrier_lost=True)
            print("receiver observed carrier loss after trigger",done,flush=True)
            # No sync, application cancellation or guest shutdown.
            qmp(monitor,"quit")
            require(client.wait(timeout=15)==0,"guest termination")
        else:
            data = json.loads(read(client,r"\{.*\}"))
            count = int(read(client,r"LM RX [0-9]+").split()[2])
            output = read(client,r"LM OUTPUT [0-9a-f]{64}").split()[2]
            report[case] = dict(blocks=blocks, receipt=data, output_sha256=output, rx_bytes=count)
            print(case,"file bytes",data["Received"],"interface RX",count,flush=True)
    signal.alarm(0)


def run():
    signal.signal(signal.SIGALRM,deadline)
    require(digest("sample-256MiB.bin")==SAMPLE,"fixture")
    result = dict(schema="lanmend-vm/1",binary_sha256=BINARY,sample_sha256=SAMPLE,boots=[])
    require(sys.argv[1:] in (["64"], ["128"], ["192"]), "choose a cut at 64, 128 or 192 MiB")
    trigger = int(sys.argv[1]) << 20
    trial("cut",result,trigger=trigger)
    require(result["progress"] == trigger, "unexpected trigger")
    frozen = digest("cut.img")
    trial("resume",result)
    # The controlled edit must affect a complete block, not a temporary write.
    with open("sample-256MiB.bin","rb") as source:
        hashes = [sha256(source.read(BLOCK)).hexdigest() for _ in range(SIZE//BLOCK)]
    intact = [int(k) for k,v in result["resume"]["blocks"].items() if v==hashes[int(k)]]
    require(intact,"nothing persisted")
    trial("damaged",result,str(min(intact)))
    trial("fresh",result)
    require(digest("cut.img")==frozen,"original checkpoint image changed")
    print(verify(result))
    with open("restart-guest.json","x",encoding="ascii") as output:
        json.dump(result,output,sort_keys=True,indent=2)
        output.write("\n")


if __name__=="__main__":
    run()
