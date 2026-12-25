"""Run on a disposable Linux CI host. No shared filesystem between the two peers."""
import contextlib
import ipaddress
import json
import secrets
import subprocess as sp
import time

network = "trial-" + secrets.token_hex(5)
sender, receiver = network + "-a", network + "-b"
sample = "/tmp/sample-256MiB.bin"
expected = "47b7e72e1dcc958d4c92fc644c7518abe064b2c468a140a01af688792f44eda5"
half = 128 * 1024**2


def docker(*args, input=None):
    proc = sp.run(["docker", *args], input=input, capture_output=True, timeout=120)
    if proc.returncode:
        # Child diagnostics could include private peer details. Keep output local.
        raise RuntimeError("peer operation failed: " + args[0])
    return proc.stdout


def ip(name):
    hosts = json.loads(docker("inspect", name))[0]["NetworkSettings"]["Networks"]
    addr = ipaddress.ip_address(hosts[network]["IPAddress"])
    assert addr.is_private and not addr.is_loopback and addr.version == 4
    return str(addr)


def receive(action, dst):
    address = ip(sender)
    assert address != ip(receiver)
    with sp.Popen(["docker", "exec", sender, "relay", "send", sample, address],
                  stdout=sp.PIPE, stderr=sp.DEVNULL) as serve:
        try:
            code = serve.stdout.readline()
            if code.count(b"#") != 2:
                raise RuntimeError("sender not ready")
            start = time.monotonic()
            data = docker("exec", "-i", receiver, "relay", action, dst, input=code)
            return json.loads(data), round(time.monotonic()-start, 3)
        finally:
            docker("restart", "--time", "0", sender)
            serve.wait(timeout=20)


def run():
    with contextlib.ExitStack() as cleanup:
        docker("network", "create", "--internal", network)
        cleanup.callback(docker, "network", "rm", network)
        for name in (sender, receiver):
            docker("run", "-d", "--name", name, "--network", network,
                   "--cap-drop=ALL", "--security-opt=no-new-privileges",
                   "--user=10001:10001", "--env", "HOME=/tmp", "--workdir", "/tmp",
                   "trial-executable", "sleep", "1200")
            cleanup.callback(docker, "rm", "-f", name)
        docker("exec", sender, "python3", "/opt/make_sample.py")
        docker("exec", receiver, "test", "!", "-e", sample)
        for i in range(5):
            dst = "/tmp/received-" + str(i)
            fresh, elapsed = receive("receive", dst)
            assert fresh["Received"] == 2*half and fresh["Reused"] == 0
            assert fresh["Sum"] == expected
            assert docker("exec", receiver, "sha256sum", dst).split()[0].decode() == expected
            target = dst + "-restart"
            pause, pre = receive("trial-pause", target)
            assert pause == dict(bytes=half, state="paused")
            docker("exec", receiver, "test", "!", "-e", target)
            docker("restart", "--time", "0", receiver)
            saved = [json.loads(line) for line in docker("exec", receiver, "relay", "list").splitlines()]
            assert any(r["path"] == target and r["state"] == "paused" and
                       r["bytes"] == half and r["total"] == 2*half for r in saved)
            receipt, post = receive("resume", target)
            assert receipt["Received"] == receipt["Reused"] == half
            assert receipt["Sum"] == expected
            assert docker("exec", receiver, "sha256sum", target).split()[0].decode() == expected
            print(json.dumps(dict(round=i+1, fresh_s=elapsed, pause_s=pre, resume_s=post,
                                  received=receipt["Received"], reused=receipt["Reused"],
                                  verified=True)), flush=True)


if __name__ == "__main__":
    run()
