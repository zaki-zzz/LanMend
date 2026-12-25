# A repeatable checkpoint between two Linux containers

[Source](https://github.com/zaki-zzz/LanMend/commit/100c2ad6f526e5764336c6540dbb127e9f217e26) · [Ubuntu build](https://github.com/zaki-zzz/LanMend/actions/runs/51777119497) · [Test log](https://github.com/zaki-zzz/LanMend/actions/runs/51777719940) · [Harness](bridge.py)

A fast connection can finish a small transfer before a tester can close both applications. Beta 2 has an optional pause for the exact 256 MiB sample. The receiver schedules only its first 32 blocks of 4 MiB. On a normal restart it verifies the cached data and downloads the remainder using a fresh invitation.

## Automated result

Two unprivileged Ubuntu 22.04 containers ran the same desktop executable in CLI mode on a private Docker bridge. They used distinct private IPv4 addresses and separate writable layers on **one Linux host**. The sender alone generated the sample. No host ports or shared data volumes were used. Each round used new destinations for the initial transfer and the recovery exercise.

| Round | Uninterrupted (s) | To pause (s) | Resume (s) | Reused (MiB) | Received on resume (MiB) |
|---:|---:|---:|---:|---:|---:|
| 1 | 3.125 | 0.798 | 2.476 | 128 | 128 |
| 2 | 3.226 | 0.750 | 2.423 | 128 | 128 |
| 3 | 2.951 | 0.808 | 2.440 | 128 | 128 |
| 4 | 2.982 | 0.691 | 2.407 | 128 | 128 |
| 5 | 3.107 | 0.808 | 2.415 | 128 | 128 |
| Median | 3.107 | 0.798 | 2.423 | 128 | 128 |

The final name was absent after each pause. The sender and receiver containers restarted before the receiver checked its persisted progress. All ten completed files matched an independent SHA-256 check. Times include launching the receiver command in Docker and end when that command returns. They exclude sender preparation, container restarts and the independent check. Bytes reflect file payload, excluding network overhead.

## What remains untested

These five trials exercise a planned checkpoint. A process crash during a write, a power cut, a physical network outage, a real router, device discovery and human usability are separate questions. The measurements above do not predict Wi-Fi speeds or establish any adoption rate.

[Try from two computers](https://zaki-zzz.github.io/LanMend/trial/) · [中文双机测试](https://zaki-zzz.github.io/LanMend/trial/?zh)

## Reproduction

The [workflow](../.github/workflows/bridge.yml) fetches a specific beta binary. After that artifact expires, build the source commit above on Ubuntu 22.04 with the matching Go toolchain and the desktop dependencies listed in [linux-compat.yml](../.github/workflows/linux-compat.yml). Substitute that executable in the test image and record its digest. Use a disposable CI host with Docker. The harness starts and restarts only its own containers and removes them on exit.

Tested executable SHA-256

`c97c1e17c41ffa8b36543c21ba8181ff77b69c378fbdf368dc4ddf654b98d084`
