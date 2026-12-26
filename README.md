# LanMend · Resume a file transfer in another folder

[简体中文](README.zh-CN.md) · [Download Beta 7](https://github.com/zaki-zzz/LanMend/releases/tag/v0.1.0-beta.7) · [Try the interactive demo](https://zaki-zzz.github.io/LanMend/move/?en) · [Desktop and CLI guide](checks/SAVE-ELSEWHERE.md)

**Sender gone?** In **History → Refresh → Finish offline**, check whether your checkpoint and an optional local copy hold every block you need. [Beta 7 guide and three-platform tests →](checks/OFFLINE-FINISH.md)

[**Cut 98,304 bytes out of the middle. Can you get them back? →**](https://zaki-zzz.github.io/LanMend/rescue/?en#gap) Move the slider, recover the file, then cut one byte more. A matching recovery page can repair one missing stretch offline without knowing where it starts. On the same 256 test cuts, the old reader recovered 63 files and the new reader recovered all 256 with identical recovery data. [Compare the runs](checks/GAP.md) · [Upgrade an old page](https://zaki-zzz.github.io/LanMend/rescue/?en#upgrade)

[**Why can six broken blocks be easier to fix than two? →**](https://zaki-zzz.github.io/LanMend/rescue/?en) Pick **Two in one group**, then **Add a second copy**. Save a [Beta 6 recovery page](https://zaki-zzz.github.io/LanMend/rescue/?en#beta) to repair a damaged download offline in your browser. Each page weighs less than 1% of its matching archive and can restore a clean cut of [up to 96 KiB from the end](https://zaki-zzz.github.io/LanMend/rescue/?en#tail). [Make one for your release with GitHub Actions](checks/RESCUE.md#publish)

[**Two damaged copies. Will the patch be 2 bytes or 4 MiB? →**](https://zaki-zzz.github.io/LanMend/repair/?en&spots) Click **Make patch and verify**, then **Add a shared error**. In this example both copies fail the same block. Asking for just the differing positions works only when the original confirms the remaining bytes. Including both JSON files, the exchanges cost **599** and **4,194,901 bytes**. [Reproduce the comparison](checks/SPOTS.md) · [Report a sample result](https://github.com/zaki-zzz/LanMend/issues/new?template=spots.yml)

[**Repair two damaged copies with a 117-byte patch →**](https://zaki-zzz.github.io/LanMend/repair/?en) Try a real 12 MiB + 117 byte sample in your browser. Click **Only A**, then **Use A + B** and **Make patch and verify**. Save the page to repeat offline with your own files and a trusted manifest. [Steps and measurements](checks/OFFLINE.md)

**Disk almost full?** Leave the partial download where it is. In **History → Refresh → Save elsewhere**, select a new destination and paste a fresh invitation for the same file. LanMend checks both locations and tells you how much file data is still needed. Confirm before it requests a single file block.

[![Two overlapping checkpoints save 224 MiB. A 31 MiB cap stops a 32 MiB request.](move/preview-en.png)](https://zaki-zzz.github.io/LanMend/move/?en&case=both)

**Try changing the limit from 31 to 32 MiB.** In the [loopback test](checks/two-places.json) we prepared two overlapping checkpoints with a damaged byte in one copy. Of 256 MiB, 224 MiB passed verification locally. The original checkpoint remained intact. The limit covers requested file data per attempt. Connecting and reading the manifest still use bandwidth.

Windows x64 · Ubuntu 22.04+ x64 · macOS arm64. Check SHA256SUMS.txt. Unsigned preview for trusted LANs. Keep both disks connected and allow space for two copies plus overhead at the new destination. The app is named Relay.

[**Try it on two computers**](https://zaki-zzz.github.io/LanMend/move/?en&case=clean#walk) · Pause once, reopen both apps, pick a new folder and check for 128 MiB reused and 128 MiB received.

[**Can the limit be zero?**](https://zaki-zzz.github.io/LanMend/move/?en&case=full) With one half of the file on each of two Windows partitions, both directions passed verification without downloading a file block. The sender still provided the manifest. [Reproduce the experiment](checks/SAVE-ELSEWHERE.md#volumes)

## Earlier tests and guides

[Beta 5 quick trial](https://zaki-zzz.github.io/LanMend/trial/?en&quick) · [What changed when the destination changed?](checks/DESTINATIONS.md) · [More tests](TESTING.md)

**Quit halfway through final assembly?** Beta 5 checks and removes its interrupted working copy on retry. Keep the original destination and allow space for two copies. [See the two-crash test](checks/ASSEMBLY.md)

**When the source changes during a pause** · In beta 5, select **Reuse matching blocks from older versions** for this transfer or use `relay resume-updated OUTPUT`. Use it only with a trusted sender who may infer which blocks you have. The destination must be unused and match the earlier path. Beta 3 can send to this receiver. [How it works and what we measured](checks/VERSIONS.md)

[Ubuntu ↔ Windows](checks/INTEROP.md) After a forced sender exit, both receivers reused 136 MiB and fetched 120 MiB. Sending from Windows required a temporary inbound rule for the WSL 2 guest on the test runner.

[How much would rsync send?](checks/BASIS.md) With a retained prefix and a last-byte edit, rsync needed 775,552 literal bytes on the repetitive demo and 134,223,232 on a seeded file. LanMend received 134,217,728 bytes on each.

**Close both apps. Reopen them. See exactly how much of the file survived.**

[**Try a 1 MiB repair in your browser →**](https://zaki-zzz.github.io/LanMend/?en#lab) Damage four cached bytes, reload and compare the extra payload with [the Windows and Linux desktop tests](checks/FOUR.md). No app or personal file needed.

[In 16 Windows tests](checks/SCATTER.md), changing 32 cached bytes cost an extra 4 MiB inside one block or 128 MiB across 32 blocks. Every restored file matched its source.

Send one file or a folder snapshot to a trusted peer on a private IPv4 network. The receiving computer chooses the destination name. No account service. This is experimental software. Use copies of non-sensitive files and a local folder you control.

[Try a transfer](https://zaki-zzz.github.io/LanMend/trial/) · [中文试用](https://zaki-zzz.github.io/LanMend/trial/?zh) · [Text guide](TESTING.md) · [Downloads](https://github.com/zaki-zzz/LanMend/releases)

Two computers · [Sender steps](https://zaki-zzz.github.io/LanMend/trial/?en#sender) · [Receiver steps](https://zaki-zzz.github.io/LanMend/trial/?en#receiver)

Choose your role, then copy the guide link for the other computer. Send the Relay invitation privately in a separate message.

The interactive guide can generate and check a disposable 256 MiB file in your browser, without Python. It also compares the release archive checksum and times both attempts locally. Feedback is voluntary and public. Never put invitations or logs in the form.

**Can't open the app?** Keep OS protections on. If you never reached a transfer, [report a launch problem · 无法启动](https://github.com/zaki-zzz/LanMend/issues/new?template=launch5.yml). Two choices and consent. Your GitHub account will be visible.

Beta 5 targets Ubuntu 22.04 x64 with desktop OpenGL and the Wayland client runtime (libwayland-client0). For beta 1 on Ubuntu 22.04, use only the glibc235 archive and its separate checksum.

## One computer · 单机试跑

Open the verified beta 5 app. Choose **Try locally → Run local test**. Keep 256 MiB free in temporary storage. Relay creates a 64 MiB sample and interrupts its own loopback transfer near halfway. It starts a new session, checks saved blocks and verifies the finished file. The two byte counts should add up to 64 MiB. No personal file, LAN peer or invitation is required. The app removes its temporary folder on completion or cancellation. Force-quitting can leave temporary files. No results are sent automatically.

打开已核对的第五版应用，选择 **单机试跑 → 开始单机试跑**，预留 256 MiB 临时空间。程序用 64 MiB 临时样本在本机传输，过半后模拟中断，重新连接、检查分块并校验。复用量与新接收量之和应为 64 MiB。无需私人文件或第二台设备。完成或取消后清理临时文件，强制退出可能留下文件。不会自动上传结果。

[Optional local report · 自愿反馈单机结果](https://github.com/zaki-zzz/LanMend/issues/new?template=local5.yml). GitHub displays your account publicly. This test covers one machine only. Keep LAN trials separate. GitHub 会公开显示账号，单机结果与双机试用分开统计。

## Guided restart test

[Upgrading from beta 1](checks/UPGRADE.md) · Nine Windows process interruptions tested with the sender, receiver or both upgraded. All nine recovered and verified the file.

[Five automated runs on two isolated Linux containers](checks/BRIDGE.md) · [What if the source changes?](checks/CHANGED.md) each reused 128 MiB of the sample. We still need volunteers on two physical computers, including reports of failed attempts.

The receiver can optionally pause the guide sample at exactly 128 MiB. Select this once on a fresh, second destination. Close both applications once the pause is confirmed, reopen and share the same file again. In History choose Refresh and Resume, then paste the new invitation. A successful clean rehearsal should report 134217728 reused bytes and 134217728 newly received bytes. Use a normal transfer for all other files. A planned pause does not test sudden power loss.

CLI users can pipe a private invitation to `relay trial-pause DEST`, then use `relay resume DEST` with a fresh invitation. The first command emits a paused receipt and leaves the final name unused.

## Desktop

Open Relay.exe on Windows. Toggle English or 简体中文 from the header when idle. On Send select a file and the LAN IP for the receiving computer to reach. Start sharing, copy the invitation and deliver it privately. The invitation is a bearer credential valid while the sender runs, at most one hour. On Receive select a folder, edit the complete target file path, paste the invitation and choose Receive / resume. Never paste invitations into issue reports. Stop sharing when finished.

To recover after both apps close, share the same source again. Use the new invitation with the exact original destination path and OS account. A changed file starts a fresh cache. The recipient cannot browse the sender. History lists up to 50 recent destinations and can select a previous path for a new invitation. Find local senders displays mDNS addresses only. Existing files are never intentionally replaced. The sender must keep the file stable and a new receiver cache needs space for two copies plus filesystem and database overhead. Older unrelated partial files and interrupted archives can consume extra space. Hard link support is required for final publication. Do not use shared writable staging locations. Only regular files and ZIP snapshots up to 256 GiB are supported. A sender packing a folder also needs temporary disk space for the archive.

## CLI

Use Go 1.27.5, a C compiler and the platform Fyne prerequisites in the workflow. Build with `go build -o relay .` or `go build -tags cli -o relay-cli .`. Run `go test ./...`. For the macOS release use the [compatible build steps](.github/workflows/mac-window.yml) from a clean checkout. The build applies a [GLFW fallback](checks/mac_format.py) in a separate module when preparing the binary. The original pixel format is always tried first.

- `relay send INPUT [LOCAL_IP]` prints an invitation on stdout. Use 127.0.0.1 for a same-machine check.
- `relay receive OUTPUT` or `relay resume OUTPUT` reads one invitation line on stdin. Byte progress is on stderr. The final JSON receipt separates verified cached content from newly downloaded payload.
- `relay plan-from OLD NEW` checks both checkpoints. `relay resume-from OLD NEW MAX_MiB` rechecks them and enforces the payload ceiling. Both read an invitation on stdin.
- `relay list` prints local SQLite records as JSON lines. Records reflect the last checkpoint. A process kill may leave a receiving label. Resume rehashes cached chunks regardless of this label.
- `relay pause OUTPUT` and `relay cancel OUTPUT` request interruption at a transfer checkpoint. Both keep partial files. Neither revokes the sender's invitation.
- `relay verify FILE` computes the whole-file SHA-256 for comparison. `relay discover` listens briefly for mDNS advertisements. Discovery is informational and never conveys a secret.

- `relay send-folder DIR [LOCAL_IP]` creates an uncompressed ZIP snapshot in the sender temporary directory and shares it as one file. In the GUI, select Share a folder and ask the recipient to save as ZIP. No automatic extraction. Symbolic links and special files are rejected. A normal stop removes the sender archive. Forced termination may leave one in temporary storage.
- `relay doctor --json [WORKDIR]` performs disposable write/sync, hard link and SQLite checks in WORKDIR or the system temp directory.
- `relay benchmark --json [WORKDIR]` runs a generated 64 MiB loopback test with cancellation, a new invitation and a verified resume. This is a dry run on one device. The two diagnostic JSON reports omit filenames, paths, IPs, invitations or file hashes. Errors on stderr can include addresses. Do not upload logs. Standard receive output contains a content digest and should stay private.

## Recovery model

The sender prehashes a stable file in 4 MiB blocks. A private invitation pins the temporary TLS certificate and carries an access secret. On a retry the receiver rechecks cached blocks, fetches missing or invalid blocks, assembles the result and compares its SHA-256 with the original manifest. Publication uses a no-replace hard link. An interrupted assembly can leave extra temporary files. Only test in a private directory on a trusted computer. Never overwrite or open an untrusted file.

Run `python restart.py ./relay 100:paired 100:flip` to interrupt two local transfers and compare a fixed 52 MiB prefix with a damaged copy. The script terminates its own children. Process termination on one computer is distinct from a reboot or a test on two devices.

This independent preview uses the working name Relay in the UI and executable. It has no affiliation with other projects named Relay. Development and test preparation were AI-assisted. See [the volunteer guide](TESTING.md).
