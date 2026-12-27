# LanMend

[128 MiB into a 132 MiB volume](checks/COMPACT.md) · Ordinary assembly ran out of space. Compact receive survived a forced stop. A separate 10 GiB Windows test recovered 511 of 512 saved blocks after one was damaged.

[Interrupt a 256 MiB transfer and reconcile both ends](checks/FIELD.md) · Three Windows loopback runs needed 128–132 MiB with the checkpoint alone and 16 MiB with two sample fragments.

[Multi-source recovery in source builds](checks/SALVAGE.md) · Combine checkpoints and overlapping local copies. Review missing bytes before receiving. Beta 7 predates this feature.

[One-byte edits and local recovery across offsets](checks/cdc-lab/README.md) · Nine reconstructions including a FastCDC regression.

**Resilient LAN file transfer and offline block recovery for Windows, macOS, and Linux.**

[简体中文](README.zh-CN.md) · [Download Beta 7](https://github.com/zaki-zzz/LanMend/releases/tag/v0.1.0-beta.7) · [Interactive Browser Labs](https://zaki-zzz.github.io/LanMend/move/?en) · [Desktop & CLI Guide](checks/SAVE-ELSEWHERE.md)

[Replay the comparison](SPEC.md) · Python 3.10+ · `python reproduce.py`

LanMend (desktop, CLI and standalone browser recovery pages) transfers large files or folder snapshots over a private IPv4 LAN — and recovers cleanly from the failure modes where ordinary transfers restart from scratch: **full destination disks, disconnected senders, unlocated mid-file byte cuts, and dual corrupted copies**.

[![Merging two overlapping checkpoints to reuse 224 MiB of a 256 MiB transfer while enforcing a 31 MiB download cap](move/preview-en.png)](https://zaki-zzz.github.io/LanMend/move/?en&case=both)

## Why LanMend

- **Move destinations mid-transfer without re-downloading**: Disk almost full? Leave the partial download in place, pick a new drive, and merge verified 4 MiB blocks from both locations with a hard download cap before requesting a single block ([SAVE-ELSEWHERE.md](checks/SAVE-ELSEWHERE.md)).
- **Finish after the sender leaves**: Combine an interrupted local checkpoint with another partial or reverse-order local copy to assemble and SHA-256-verify the complete file offline ([OFFLINE-FINISH.md](checks/OFFLINE-FINISH.md)).
- **Standalone `<1%` HTML rescue & differential patches**: Bundle a single-file HTML rescue page alongside public releases to repair any single missing stretch up to **96 KiB** offline without knowing the cut offset ([GAP.md](checks/GAP.md), [RESCUE.md](checks/RESCUE.md)), or combine two differently damaged 12 MiB copies using a **117-byte** patch ([OFFLINE.md](checks/OFFLINE.md)).

---

## Try It in Your Browser (Zero Install, Offline-Capable)

Every recovery mechanism has an interactive browser lab you can test right now without personal files or a second machine:

| Scenario | Interactive Demo | Measured Result & Reproducible Protocol |
|---|---|---|
| **Unlocated mid-file cut (≤ 96 KiB)** | [Cut 98,304 bytes anywhere →](https://zaki-zzz.github.io/LanMend/rescue/?en#gap) | Recovers **256 / 256** fixed cut positions (up from 63 / 256 in the v1 reader using identical parity records); refuses output at 98,305 bytes. [GAP.md](checks/GAP.md) · [Upgrade old rescue page](https://zaki-zzz.github.io/LanMend/rescue/?en#upgrade) |
| **Release archive rescue page (`<1%` overhead)** | [Parity groups & tail cuts →](https://zaki-zzz.github.io/LanMend/rescue/?en) | Single-page offline repair for [Beta 6 archives](https://zaki-zzz.github.io/LanMend/rescue/?en#beta) and [96 KiB tail truncations](https://zaki-zzz.github.io/LanMend/rescue/?en#tail). [Generate via GitHub Actions](checks/RESCUE.md#publish) |
| **Two damaged copies → 117-byte patch** | [Combine copy A + copy B →](https://zaki-zzz.github.io/LanMend/repair/?en) | Single copy needs **4,194,421 B**; combining two differently damaged 12 MiB copies needs only **117 B**. [OFFLINE.md](checks/OFFLINE.md) |
| **Same-block collision (599 B vs. 4 MiB)** | [Spot repair vs. shared error →](https://zaki-zzz.github.io/LanMend/repair/?en&spots) | Exchanges **599 B** when errors sit at distinct offsets vs. **4,194,901 B** full-block fallback when one error is shared. [SPOTS.md](checks/SPOTS.md) · [Sample feedback](https://github.com/zaki-zzz/LanMend/issues/new?template=spots.yml) |
| **Cross-drive checkpoint merge & byte cap** | [31 MiB vs. 32 MiB cap →](https://zaki-zzz.github.io/LanMend/move/?en&case=both) | Reuses **224 MiB** across two overlapping 256 MiB checkpoints (with 1 corrupted byte) or [0 MiB payload across two complementary partitions](https://zaki-zzz.github.io/LanMend/move/?en&case=full). [two-places.json](checks/two-places.json) |
| **Block-level corruption cost** | [1 MiB damage lab →](https://zaki-zzz.github.io/LanMend/?en#lab) | 32 corrupted bytes cost **4 MiB** inside 1 block vs. **128 MiB** scattered across 32 blocks. [FOUR.md](checks/FOUR.md) · [SCATTER.md](checks/SCATTER.md) |

---

## Quickstart (Desktop & CLI)

### 1. Single-Machine Loopback Self-Test (No Second Computer Needed)

1. Download the [Beta 7 archive](https://github.com/zaki-zzz/LanMend/releases/tag/v0.1.0-beta.7) for **Windows x64**, **Ubuntu 22.04+ x64** (`libwayland-client0` + desktop OpenGL), or **macOS arm64**, and verify `SHA256SUMS.txt`.
2. Launch Beta 7’s **`Relay`** (`Relay.exe` on Windows) and choose **Try locally → Run local test** (requires 256 MiB free temporary space).
3. The app generates a disposable 64 MiB sample, interrupts transfer near halfway, reconnects, rehashes cached blocks, and verifies that `reused + newly received = 64 MiB` before cleaning up. (Optional public self-test feedback: [single-machine](https://github.com/zaki-zzz/LanMend/issues/new?template=local5.yml) · [launch issue](https://github.com/zaki-zzz/LanMend/issues/new?template=launch5.yml) — never paste private invitations or logs.)

### 2. Two-Computer LAN Transfer

Use the interactive two-machine walkthrough ([Two-machine trial](https://zaki-zzz.github.io/LanMend/trial/) · [Sender steps](https://zaki-zzz.github.io/LanMend/trial/?en#sender) · [Receiver steps](https://zaki-zzz.github.io/LanMend/trial/?en#receiver) · [Beta 5 quick trial](https://zaki-zzz.github.io/LanMend/trial/?en&quick) · [Change-folder walkthrough](https://zaki-zzz.github.io/LanMend/move/?en&case=clean#walk) · [TESTING.md](TESTING.md)):

- **Send**: Select a file (or folder snapshot up to 256 GiB) and your LAN IPv4 address, click **Start sharing**, and send the bearer invitation privately to the recipient (valid while running, up to 1 hour; pins the ephemeral TLS certificate).
- **Receive / Resume**: Select a destination folder, paste the invitation, and start. If interrupted:
  - **Same folder**: **History → Refresh → Resume** with a fresh invitation.
  - **New folder / full disk**: **History → Refresh → Save elsewhere** to merge blocks from old and new paths under an explicit MiB cap.
  - **Sender offline**: **History → Refresh → Finish offline** using local checkpoints/copies ([OFFLINE-FINISH.md](checks/OFFLINE-FINISH.md)).

---

## CLI Reference & Build from Source

Build with Go 1.27.5, a C compiler, and Fyne platform prerequisites (see [`.github/workflows/mac-window.yml`](.github/workflows/mac-window.yml) and [`checks/mac_format.py`](checks/mac_format.py) for macOS):

Source builds use **LanMend**. The published Beta 7 download still uses `Relay`. The table uses `lanmend` on PATH. From a local directory run `./lanmend` on Linux or `.\LanMend.exe` on Windows. See [desktop builds](checks/IDENTITY.md) for version resources, macOS instructions and legacy aliases.

```sh
go build -o lanmend .            # Desktop GUI + CLI
go build -tags cli -o lanmend-cli .  # Headless CLI only
go test ./...
```

| Command | Purpose |
|---|---|
| `lanmend send INPUT [LOCAL_IP]` / `lanmend send-folder DIR [LOCAL_IP]` | Prehash in 4 MiB blocks (or pack uncompressed folder ZIP) and print private TLS-pinned invitation to `stdout` |
| `lanmend receive OUTPUT` / `lanmend resume OUTPUT` | Read one invitation line from `stdin`, transfer missing/corrupted blocks, emit JSON receipt (`reused` vs. `downloaded` bytes) |
| `lanmend plan-from OLD NEW` | Verify cached blocks across two checkpoints and report remaining MiB needed |
| `lanmend resume-from OLD NEW MAX_MiB` | Resume into `NEW` reusing verified blocks from `OLD` while enforcing `MAX_MiB` payload ceiling |
| `lanmend resume-updated OUTPUT` | Reuse unchanged 4 MiB blocks when a trusted sender modified the source file during a pause ([VERSIONS.md](checks/VERSIONS.md)) |
| `lanmend pause OUTPUT` / `lanmend cancel OUTPUT` / `lanmend trial-pause DEST` | Stop cleanly at a block checkpoint (or pause guide sample at 128 MiB) while retaining cached chunks |
| `lanmend list` / `lanmend discover` / `lanmend verify FILE` | Inspect local SQLite checkpoint ledger, view informational mDNS LAN addresses, or compute whole-file SHA-256 |
| `lanmend doctor --json [WORKDIR]` / `lanmend benchmark --json [WORKDIR]` | Verify write/sync, hard-link, and SQLite support, or run an automated 64 MiB interrupt-and-resume benchmark |

---

## Recovery Model, Verification Studies & Safety Notes

- **4 MiB block model & atomic publication**: The sender prehashes a stable file in 4 MiB blocks. On retry, the receiver rehashes cached chunks regardless of stale process labels, fetches only missing or invalid blocks, verifies the whole-file SHA-256 against the manifest, and publishes via a no-replace hard link. Interrupted final assembly cleans up its own tracked working file on retry ([ASSEMBLY.md](checks/ASSEMBLY.md)).
- **Reproducible engineering benchmarks**:
  - Cross-OS crash recovery (`Ubuntu ↔ Windows`): [INTEROP.md](checks/INTEROP.md) · Linux container pairs: [BRIDGE.md](checks/BRIDGE.md) · Cross-beta upgrades: [UPGRADE.md](checks/UPGRADE.md)
  - Destination path changes & socket byte accounting: [DESTINATIONS.md](checks/DESTINATIONS.md) · Source edits during pause: [CHANGED.md](checks/CHANGED.md) · Comparison with `rsync`: [BASIS.md](checks/BASIS.md)
  - Local process-kill harness: `python restart.py ./lanmend 100:paired 100:flip`
- **Experimental preview constraints**: Release archives are unsigned previews intended for trusted private IPv4 networks and non-sensitive copies in user-owned folders. Allow disk space for two copies plus SQLite/filesystem overhead at the receiving destination (and temporary ZIP space when sending folders; symlinks and special files are rejected). Rescue pages contain parity data derived from the original file and carry the same confidentiality requirements as the file itself.

*Independent open-source software (older packages use the name `Relay`). Development and test harnesses were AI-assisted.*
