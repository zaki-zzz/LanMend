# Can an interrupted beta 1 transfer finish after an upgrade?

All nine Windows x64 loopback transfers finished with verified contents and reused data. Each began with the published [beta 1](https://github.com/zaki-zzz/LanMend/releases/tag/v0.1.0-beta.1) binaries on both ends. The test stopped both processes, confirmed the destination did not exist, then used a new invitation and the same source, receiver profile and destination. The table shows which ends switched to [beta 2](https://github.com/zaki-zzz/LanMend/releases/tag/v0.1.0-beta.2) **after** interruption.

| Sender beta | Receiver beta | Stop threshold (MiB) | Reused (MiB) | Received after restart (MiB) |
|---:|---:|---:|---:|---:|
| 2 | 2 | 32 | 36 | 220 |
| 2 | 2 | 128 | 132 | 124 |
| 2 | 2 | 192 | 196 | 60 |
| 1 | 2 | 32 | 40 | 216 |
| 1 | 2 | 128 | 140 | 116 |
| 1 | 2 | 192 | 196 | 60 |
| 2 | 1 | 32 | 32 | 224 |
| 2 | 1 | 128 | 136 | 120 |
| 2 | 1 | 192 | 200 | 56 |

The threshold triggers termination when the receiver reports progress. In-flight writes can finish before termination, so reuse varies. Each row represents one trial. Reused and newly received file payload total 256 MiB. Network overhead is excluded. The history contained one verified entry for the destination in every case. Independent SHA-256 checks of each original and finished file matched the receipt.

[Raw Windows results](windows-upgrade.jsonl) · [Test script](upgrade.py)

## Reproduce on Windows

Extract the two Windows archives to different folders after verifying their checksums. From the repository root, run the command below with Python 3 and at least 1 GiB available. The script checks both executable hashes, creates its own temporary folders and only terminates its own subprocesses.

```powershell
python checks/upgrade.py C:\beta1\Relay.exe C:\beta2\Relay.exe
```

The sample consists of 256 consecutive 1 MiB blocks, each filled with its zero-based block index. Its SHA-256 is `4eeeefa9b7aaed4b73d42682c623a108faef7a98c317e8960fae66bd5f003d61`. It differs from the [guided sample](https://zaki-zzz.github.io/LanMend/trial/). These automated checks exercise the CLI of the packaged Windows applications on a single machine. They do not establish usability, recovery after power loss, or compatibility with future versions.
