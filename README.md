# LanMend

**Resume a LAN transfer across drives.** LanMend checks the blocks you already have and requests only the missing ones.

**[One bad byte in a saved block](checks/REPAIR.md)** · In an 8 MiB loopback test, `repair` fetched 4 KiB of file data where `resume-from` fetched 4 MiB. Each scan also needed 3,096 bytes of maps. Four controls tied on file bytes. Try `python -IB checks/test_repair_replay.py` offline or build the new CLI to run the transfers.

**[17 files on disk. Why did only 16 count?](checks/RESTART.md)** A virtual network cut left one empty block file in a pilot. In three separate Linux guest trials, resuming a 256 MiB download required 192, 128 and 64 MiB. Changing one byte in a saved block cost 4 MiB each time. [Replay the receipts](checks/RESTART.md#replay-the-receipts) with `python -IBS checks/restart_checks.py`.

**[Four damaged pages each. Why does placement matter?](https://zaki-zzz.github.io/LanMend/release-pages.html#en/windows/0246/ab)** Try all 70 patterns on three release archive prefixes. The fine CLI and zsync with 1 KiB blocks needed no file bytes in 420 cases. At 4 KiB, zsync fetched file bytes in 360. [Check the ranges and metadata](checks/RELEASE-PAGES.md).

**[Try the recovery demo](https://zaki-zzz.github.io/LanMend/move/?en&case=both)** · [Download Beta 8](https://github.com/zaki-zzz/LanMend/releases/tag/v0.1.0-beta.8) · [简体中文](README.zh-CN.md)

**[Run four recoveries on one computer](checks/FINE.md)** · Add a 131,073-byte header to a damaged copy. The previous CLI fetched 16 KiB. The new one finds all four pages locally by measuring from the end of the file. [Check the 36 pairs and limits](checks/END.md). Extract the fine CLI 2 kit and run `python -IB Try.py` with Python 3.10+.

The browser demo uses a 256 MiB example. Two folders cover **224 MiB** after overlaps are counted once. The remaining **32 MiB** exceed the 31 MiB limit. Select **Set exact limit** to see the decision change. The demo only calculates sizes.

[![Merging two overlapping checkpoints to reuse 224 MiB of a 256 MiB transfer while enforcing a 31 MiB download cap](move/preview-en.png)](https://zaki-zzz.github.io/LanMend/move/?en&case=both)

[Run both checks](#1-test-beta-8-on-one-computer) · [Desktop & CLI Guide](checks/SAVE-ELSEWHERE.md) · [Interactive Browser Labs](https://zaki-zzz.github.io/LanMend/move/?en)

[Replay the comparison](SPEC.md) · Python 3.10+ · `python reproduce.py`

**[Can two damaged copies finish a transfer?](checks/JOIN.md)** On the 4 MiB test, the fine CLI needed 16,384 file bytes from the sender before the change. With complementary damage it now needs zero, plus the manifest and maps. One shared bad page still costs 4,096 file bytes. [Three hosts and two controls](checks/JOIN.md#same-input-two-other-tools) show where zsync ties and rsync sends less.

**[What if one copy has an extra header?](checks/OFFSETS.md)** A 37-byte shift used to hide four intact pages. The updated fine CLI finds them using a neighbouring chunk. Run `python -IB checks/offset_report.py` in a source checkout to replay all 24 Windows receipts. Use the fine CLI kit or a source build.

**[When the next chunk no longer matches](checks/ANCHORS.md)** The CLI can now locate pages using a different neighbour for each copy. On two additional files, 12 of 48 paired conditions dropped from 16,384 file bytes to zero. The other 36 already needed zero. [Check the 37-byte case on three hosts](checks/ANCHORS.md#earlier-37-byte-header-trial-on-three-hosts).

**[Explore the first eight pages](https://zaki-zzz.github.io/LanMend/page-gap.html#en/single/1/ab)** Change which four pages are damaged. With alternating damage the fine CLI recovered all file bytes locally. zsync fetched 28 KiB at 4 KiB blocks and zero at 1 KiB. [See the control costs and the case zsync wins](checks/SHARED-PAGE.md).

**[What if copy B has no intact chunk?](checks/SHARED-PAGE.md)** A verified 4 KiB page from A can locate shifted data in B. [The first CLI trial](checks/SHARED-PAGE.md#linux-comparisons) lost six cases to 4 KiB zsync one byte outside the window. [CLI 2](checks/END.md) matched the archived zsync file payloads in all 36 cases. Map sizes and protocol traffic differ.

**[One bad byte in a stopped transfer](checks/PAGES.md)** · The optional CLI fetched 4,096 bytes for the damaged chunk instead of 301,300. It still needed the absent suffix. See the map costs and the all-zero control. Both peers need the fine CLI. [See the three-OS replay and why rsync ties at 4 KiB](checks/REFINEMENT.md).

**[Lost the task database?](checks/HANDOFF.md)** Linux, Windows and macOS each recovered 33,253,132 bytes from the same damaged copy. Replay all five cases offline with `python -I -B checks/handoff_report.py`. The comparison includes an rsync win.

<details>
<summary>Recovery tests and limitations</summary>

[128 MiB into a 132 MiB volume](checks/COMPACT.md) · Ordinary assembly ran out of space. Compact receive survived a forced stop. A separate 10 GiB Windows test recovered 511 of 512 saved blocks after one was damaged.

[Interrupt a 256 MiB transfer and reconcile both ends](checks/FIELD.md) · Three Windows loopback runs needed 128–132 MiB with the checkpoint alone and 16 MiB with two sample fragments.

[Multi-source recovery in Beta 8](checks/SALVAGE.md) · Combine checkpoints and overlapping local copies. Review missing bytes before receiving.

[One-byte edits and local recovery across offsets](checks/cdc-lab/README.md) · Nine reconstructions including a FastCDC regression.

</details>

## Why LanMend

- **Reuse verified blocks after switching drives**: Disk almost full? Leave the partial download in place, pick a new drive, and merge verified 4 MiB blocks from both locations with a hard download cap before requesting a single block ([SAVE-ELSEWHERE.md](checks/SAVE-ELSEWHERE.md)).
- **Finish after the sender leaves**: Combine an interrupted local checkpoint with another partial or reverse-order local copy to assemble and SHA-256-verify the complete file offline ([OFFLINE-FINISH.md](checks/OFFLINE-FINISH.md)).
- **Standalone `<1%` HTML rescue & differential patches**: Bundle a single-file HTML rescue page alongside public releases to repair a single missing stretch up to **96 KiB** offline without knowing the cut offset ([GAP.md](checks/GAP.md), [RESCUE.md](checks/RESCUE.md)), or combine two differently damaged 12 MiB copies using a **117-byte** patch ([OFFLINE.md](checks/OFFLINE.md)).

---

## Try It in Your Browser (Zero Install, Offline-Capable)

Try these recovery examples in your browser with sample data and one computer.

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

### 1. Test Beta 8 on one computer

[Windows x64](https://github.com/zaki-zzz/LanMend/releases/download/v0.1.0-beta.8/LanMend-windows-amd64.zip) · [Ubuntu 22.04 x64](https://github.com/zaki-zzz/LanMend/releases/download/v0.1.0-beta.8/LanMend-linux-amd64.tar.gz) · [macOS arm64](https://github.com/zaki-zzz/LanMend/releases/download/v0.1.0-beta.8/LanMend-macos-arm64.tar.gz)

Compare the archive’s SHA-256 with [`SHA256SUMS.txt`](https://github.com/zaki-zzz/LanMend/releases/download/v0.1.0-beta.8/SHA256SUMS.txt). Extract the entire archive into a new private folder. The package root contains `START.md`, `Run-local.py`, `BUILD.json` and `checks/`. The Linux desktop build needs OpenGL and `libwayland-client0`.

The Windows executable is unsigned. The macOS app has no Developer ID signature or notarization. If the OS blocks launch, stop and leave its protections enabled.

**Two automated checks on all three platforms.** Open a terminal in the package root. Use Python 3.10+ with SQLite. Reserve 2 GiB on a local home volume that supports hard links. If needed, replace `python` with `py -3` on Windows or `python3` on Linux and macOS.

```sh
python -I -B Run-local.py
```

The first check interrupts a 256 MiB sample transfer and compares recovery with and without two local copies. The second stops the compact receiver, flips one saved bit, resumes and checks the final SHA-256. Both run on loopback. Look for `PASS 2/2` and the new `LanMend-Trials/run-…` folder under your home directory.

**Desktop test without Python.** Open `LanMend.exe` on Windows, `lanmend` on Linux or `LanMend.app` on macOS. Choose **Try locally → Run local test** with 256 MiB free in temporary storage. The app interrupts and resumes a separate 64 MiB sample. Reused and newly received bytes should total 64 MiB.

### 2. Two-Computer LAN Transfer

**Test with two physical computers.** Use Beta 8 on both ends of a trusted private LAN. Follow the two-computer steps in the bundled `START.md`. Run `field-send` and `field-receive`, keep the invitation private and reconcile `sender.json` with `receiver.json` using `checks/field_pair.py`. The [test protocol](checks/FIELD.md#two-operators-on-a-trusted-private-lan) cuts an HTTP response while the network stays up.

[Report a Beta 8 result](https://github.com/zaki-zzz/LanMend/issues/new?template=recovery8.yml). Five selections, including failed starts. Your GitHub account and choices will be public. Keep invitations and raw reports private.

Earlier desktop walkthroughs ([Two-machine trial](https://zaki-zzz.github.io/LanMend/trial/) · [Sender steps](https://zaki-zzz.github.io/LanMend/trial/?en#sender) · [Receiver steps](https://zaki-zzz.github.io/LanMend/trial/?en#receiver) · [Beta 5 quick trial](https://zaki-zzz.github.io/LanMend/trial/?en&quick) · [Change-folder walkthrough](https://zaki-zzz.github.io/LanMend/move/?en&case=clean#walk) · [TESTING.md](TESTING.md)).

- **Send**: Select a file (or folder snapshot up to 256 GiB) and your LAN IPv4 address, click **Start sharing**, and send the bearer invitation privately to the recipient (valid while running, up to 1 hour; pins the ephemeral TLS certificate).
- **Receive / Resume**: Select a destination folder, paste the invitation, and start. If interrupted:
  - **Same folder**: **History → Refresh → Resume** with a fresh invitation.
  - **New folder / full disk**: **History → Refresh → Save elsewhere** to merge blocks from old and new paths under an explicit MiB cap.
  - **Sender offline**: **History → Refresh → Finish offline** using local checkpoints/copies ([OFFLINE-FINISH.md](checks/OFFLINE-FINISH.md)).

---

## CLI Reference & Build from Source

Build with Go 1.27.5, a C compiler, and Fyne platform prerequisites (see [`.github/workflows/mac-window.yml`](.github/workflows/mac-window.yml) and [`checks/mac_format.py`](checks/mac_format.py) for macOS):

Beta 8 uses **LanMend** (`--version` prints `LanMend 0.1.0-beta.8`). Beta 7 used `Relay`. The table assumes `lanmend` is on PATH. In the Beta 8 package directory, use `.\LanMend.exe` on Windows, `./lanmend` on Linux or `./LanMend.app/Contents/MacOS/lanmend` on macOS. See [desktop builds](checks/IDENTITY.md) for version resources and legacy aliases.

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
- **Experimental preview constraints**: Use the preview on trusted private IPv4 networks with non-sensitive copies in user-owned folders. Budget space for two copies in ordinary mode or one in [compact mode](checks/COMPACT.md), plus metadata and any existing checkpoints. Use ordinary mode to move a checkpoint or add local copies. Folder snapshots also need temporary ZIP space on the sender. Symlinks and special files are rejected. Rescue pages contain parity data derived from the original file and carry the same confidentiality requirements as the file itself.

*Independent open-source software (older packages use the name `Relay`). Development and test harnesses were AI-assisted.*
