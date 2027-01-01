# Recovery payload · 恢复传输量

## Recover inside an interrupted block · 从旧断点内部抢救

On feature/checkpoint-pages add `plan-repair OLD NEW` and
`repair OLD NEW SHA256 MAX_BYTES`. Read an invitation from stdin. OLD and
NEW are distinct destination paths. Keep the registered OLD checkpoint
read-only. No donor paths, ledger migration, new wire routes or desktop
changes. Prefer verified whole blocks at NEW and OLD. Only OLD supplies
partial content, from the corresponding regular, single-link block file
of exactly the expected length. Missing or short blocks cost full payload.

For each damaged block compare aligned chunks against the v1 map. For
the first two mismatching chunks longer than 4096 bytes, check v2 pages
relative to each chunk start, including short final pages. Count map
bodies per scan. Recheck local selections before requesting data for
that block. Do not increase a reviewed mask, even after a change. Use
ordinary block requests for missing blocks. Keep existing chunk, block
and final SHA-256 checks. Bound open files by worker count. No approved
transfer if no bytes are reusable. Keep all existing modes unchanged.

Preview JSON counts whole local blocks in Checkpoint, retained parts
of damaged blocks in Recovered, and remote file bytes in Received.
Reused = Checkpoint + Recovered. Copies is empty. MapBytes excludes
the manifest. Approval checks digest and byte cap against a new scan.
Insufficient budget and preview must not download file bodies. File
payload excludes maps, retries across commands and connection overhead.
Use only with a trusted sender, as requested ranges reveal local matches.

Compare resume-from and repair over local TLS on identical registered
checkpoints for a synthetic file. Primary condition changes byte zero
of the first 4 MiB block. Require reduction of that block from 4194304
to 4096 file bytes. Include unchanged, missing, truncated and fully
changed controls. Check both output digests, exact and one-byte-low
caps, unchanged OLD and map bytes. Report ties and added map cost.
No physical link, traffic, timing or competitor claim. Keep the guest
restart measurements separate. Replay the stored receipts offline
with python reproduce.py in under 180 seconds.

通过旧目标路径和新目标路径选择登记过的断点，旧断点只读，无需另备副本。
优先复用新旧位置的完好块。仅细分旧位置等长、普通、单链接的损坏块。
按发送端分块对齐，最多取两个缺失片段核验相对起点的 4096 字节页。
完整块、损坏块内保留量、正文和单次清单分开计数。预览和预算少一字节
时不取正文。传输前重查本地匹配，禁止扩大已审范围。只连接可信发送端。
同一合成断点对照整块恢复和新路径，保留无收益组，另验源断点与成品。
只测回环正文，虚拟机中断实验单列。

## Receiver restart after a virtual link cut · 虚拟断链后冷启动接收端

The two Linux guests use the pinned fine-cli-2 Linux x64 release, distinct
kernel boots and one private virtual Ethernet segment. Use make_sample.py,
64 distinct 4 MiB blocks. Start ordinary receive on a fresh ext4 volume.
At the first progress report reaching each target (64, 128 and 192 MiB
in separate runs), request link-down. Confirm the
receiver observed carrier loss before terminating the guest without a
guest shutdown. Never restart the host. No stop button or trial pause.

From separate copies of that stopped receiver disk, resume with all
saved blocks and with one valid block changed. Compare against a new
empty disk with no prior checkpoint. Check the saved block hashes before
each retry and the whole output after each finish. The reported Reused
must equal the sum of independently matched full blocks, Received must
account for the rest and changing one intact block must cost exactly
4 MiB. Record the last progress seen separately from persisted bytes.
Report the receiver's interface RX delta independently for completed
transfers. Require payload through payload + 12.5% + 2 MiB, and on each
resume strictly below the size of a fresh payload. These are trial
checks for unaccounted transfers, not protocol limits. No speed, total traffic, physical power loss,
Wi-Fi or separate physical host claim. Never archive invitations, raw
console output, disk images, paths or machine identifiers. Keep 24 distinct
one-way hashes of ephemeral kernel boot IDs for the three runs. A replay
must cover all three goals without substitutions.

两台独立启动的 Linux 虚拟机使用封闭虚拟链路和已发布的 CLI。接收进度
分别达到 64、128 和 192 MiB 时切断虚拟链路，确认客体网卡失去载波，再终止接收虚拟机。
比较空盘、原断点和故意改坏一个有效块的副本。以落盘块逐个验算复用量，
成品另验全文摘要。仅计文件正文，不外推到双物理机、断电或 Wi-Fi。
复算三次从空盘开始所需的文件字节总和，与三次使用原断点的总和比较。
改坏一个有效块的三次和预试单独统计。网卡接收量必须覆盖正文且不超过
正文的 112.5% 加 2 MiB，两次恢复均须小于全文件大小。

## Cross-version comparison · 跨版本对照

Compare file payload bytes for the same source digest, offset and saved prefix. Separate rsync literal data, LanMend received bytes and protocol overhead. Keep the repeated demo and seeded sample separate. Report both --partial-dir and --copy-dest, edits and returns. Validate recovered SHA-256 and byte totals.

同一源摘要、改动偏移、保存前缀下对比内容字节数，区分 rsync 新传、LanMend 接收与协议开销。高重复和低重复样本分开，保留两种 rsync 策略、改动与恢复原件，核对成品摘要和总字节。

Scope is an archived comparison of Windows receiver and Ubuntu rsync receipts. No new network timing, universal advantage or physical two-machine result follows. Do not delete checkpoints during measurement. A new chunker needs a separate versioned comparison with shifted, repeated and seeded content before promotion.

当前复算 Windows 接收端与 Ubuntu rsync 历史回执，未测新网络耗时、全面领先或双物理机。测量保留旧断点。新分块器推广前必须单独用错位、重复、低重复样本做版本对比。

## Release check · 发布检查

[Review rules / 评审规则](AGENTS.md) · [Evidence / 证据](evidence/claim.json)

Run `python reproduce.py` from the repository root with Python 3.10+ and the standard library. This replays a bounded comparison offline. Source review and a fresh run of `python reproduce.py --promote` are required for every public claim.

Python 3.10+ 标准库即可在仓库根目录离线复算。每次公开宣传前须复核原始来源并在对应提交重新执行推广检查。

## CDC lab · 分块试验

The standalone lab preserves the production protocol. Compare 4 MiB same-offset blocks, FastCDC (64/256/1024 KiB, normalization 2) and the union of verified ranges. SHA-256 and length identify each reusable chunk. Overlaps must count only once. Rebuild each candidate, check output SHA-256, and separate modeled missing content from measured rsync literals. Retain the original 16 MiB Linux receipts and rerun the exact 256 MiB inputs in checks/BASIS.md. Record counterexamples and exclude CPU timing from the correctness criterion.

独立实验不更改传输协议。对比同位置 4 MiB 固定分块、FastCDC 和两者已校验区间的并集。每段核对长度和 SHA-256，重叠处仅计一次。逐个重建成品并验摘要。估计缺失量和 rsync 实测新传字节分开列出。保留 16 MiB Linux 回执，复测原 256 MiB 样本。报告反例，性能计时不计入正确性标准。

After observing that both methods missed 128 MiB on the repetitive demo, add an exploratory fourth arm. Combine their verified ranges with 4 KiB aligned matches at any offset on that grid. Report the digest budget for a naive full basis index and the number of unique digests. Do not treat this post hoc control as a network speed claim.

看到原演示样本两种方法都缺 128 MiB 后，追加探索性第四组。将按 4 KiB 对齐、可跨位置复用的匹配段加入并集。报告完整索引的摘要字节预算和去重摘要数。该组是事后对照，不声称网络提速。

## Desktop identity · 桌面发行标识

New native builds read VERSION. Windows ships LanMend.exe with file and
product metadata, Linux ships lanmend, macOS ships LanMend.app with the
lanmend executable. The window, header, --help and --version identify
LanMend. Beta 7 archives retain their original names. Leave the Fyne
application ID, mDNS service, invitation, ledger, lock and chunk formats
intact. Old scripts can use a local relay alias. No protocol change.

Compare the four Windows string fields ProductName, ProductVersion,
FileVersion and OriginalFilename on Beta 7 and a fresh candidate. Check the
actual version resource, CLI and a paused Beta 3 transfer in both recovery
modes. Record missing fields, executable digests and reused bytes. The
offline replay checks receipts only. A populated resource does not imply
a trusted signature, notarization or a test on two physical machines.

新版以 VERSION 为版本源，统一窗口、帮助、版本输出、程序文件及包内标识。
保留旧应用标识、局域网服务、邀请协议、账本、锁和分块目录。历史包按原名读取。
对照 Beta 7 与本次 Windows 候选程序的四项版本字段，实测 Beta 3 暂停后的
两种恢复模式。离线命令复核回执。代码签名、公证和双物理机实验各自单独验收。

## Multi-source recovery v1 · 多来源恢复

Keep the existing invitation, manifest, ordinary 4 MiB transfer, checkpoint and
offline formats. Add opt-in plan-salvage DEST [--from OLD] SEED... and
salvage DEST SHA256 MAX_BYTES [--from OLD] SEED... with the invitation on
stdin. The desktop must offer the same file selection and a cancellable
quote before payload. Read up to eight explicit regular files (up to 256
GiB total) and only registered checkpoints. Do not send local paths or
file digests. Treat the sender as trusted because skipped data reveals
matches. Keep ordinary transfers compatible with old clients.

Use the pinned FastCDC implementation with 64/256/1024 KiB min/target/max,
normalization 2, reset at each 4 MiB block. Only for missing whole blocks,
fetch a bounded length and SHA-256 map over the pinned channel. The sender
returns selected chunks in increasing order for a nonempty 64-bit mask.
Validate the full layout, chunks, blocks and final file. Count checkpoint,
per-file and received content bytes without overlap. Report map bytes
separately from payload. Reject changed inputs, stale expected digest,
unsupported maps and over-budget requests without extra fallback payload.
Planning must not create a transfer job, checkpoint or output. Keep
verified checkpoint blocks after interruption. Prior copies remain intact.

Compare normal receive and salvage on identical shifted and damaged
fixtures over real local TLS connections. Test overlapping copies, stale
donors and approval refusal. Reconcile planned vs received bytes, receiver
SHA-256 and the archived control. Report regressions and limitations.

保留现有邀请、清单、普通传输、断点和离线格式。仅在用户选择后启用多来源抢救，
可合并原路径与目标断点，最多选八份副本，合计不超过 256 GiB。仅给可信发送方使用，
跳过哪些数据会暴露匹配情况。接收前显示逐来源复用量和还需传输的文件字节数，
分块清单另计。预览不创建任务、断点或成品。超出预算、摘要变化、来源失效时停止，
不自动扩大下载。用真实回环对照普通传输，核对分块、成品、回执及原件完整性。

## Metered field trial v1 · 双端计量试跑

Run an opt-in isolated experiment on the fixed 256 MiB guide sample. Do not change ordinary requests, mDNS, the ledger format or desktop behavior. Use the production TLS certificate pin and invitation checks, with a separate field-only phase header. No private files. No automated network changes. Sender binds only an explicitly selected private or loopback IPv4 address. Receiver writes only into new scratch directories under the chosen parents. Neither report may contain the invitation, addresses, certificate, paths, usernames or machine IDs.

CLI commands are `field-send IP SENDER.json` and `field-receive RECEIVER.json [OLD_PARENT NEW_PARENT]`. Sender prints a fresh invitation on stdout and stops on a line from stdin after the transfer. Receiver reads one invitation on stdin. Never overwrite a report. The common fields are Schema ("lanmend-field/1"), Role ("sender" or "receiver"), Run (64 lowercase hex chars derived from the ephemeral certificate fingerprint with domain separation), OS, Arch, Version, Route ("loopback" or "private-ip") and Sum (trialDigest). No report establishes physical separation, radio failure or authorship.

Both add Phases with exactly the keys baseline, cut, resume, salvage. Sender phases carry integer Payload, Maps, Manifests (HTTP response body bytes accepted by Write), and Cuts (count of shortened block responses). Receiver phases carry integer Received, Reused, ElapsedMS and boolean Verified. Receiver also has Checkpoint (bytes), Copies (two integer byte counts) and MapBytes. All monetary, speed and traffic claims are out of scope. Report unverified transport overhead separately from file bytes. Reject unknown fields, duplicates, bad digests, counts and mixed runs when pairing.

1. Transfer an ordinary clean baseline to an empty location. Re-read and verify the completed SHA-256.
2. In a separate attempt, send at most 2 MiB of each requested 4 MiB block with zero-based index >=32, retaining the declared length. The resulting incomplete HTTP body must interrupt the real receiver. Save only full verified blocks. The successful checkpoint can vary with worker scheduling. Do not silently use the planned halfway size.
3. Reopen that checkpoint twice, delivering to separate new paths. First use only its intact blocks. Then additionally make the synthetic sample ranges [120,192) and [188,240) MiB available as local seed files. Verify final SHA-256 on every completed run and compare the planned and actual content bytes. No checkpoints from the baseline or resume output may leak into another attempt.
4. Compare sender and receiver at equal file digest and retained checkpoint. Measure additional content saved versus checkpoint-only recovery, record map bytes separately and preserve interruption waste. Count verified file content once. A loopback trial remains local even across volumes.

试跑只使用固定 256 MiB 合成文件。四轮依次为全量对照、文件块传到一半截断、仅用原断点、原断点加两份有交叠的本地副本。截断时保留原始声明长度，触发真实读取失败。并发保存的块数以实际落盘并复验的记录为准。完成场景逐个重新校验成品。报告区分发送端写入的响应正文、接收端已验证内容、分块清单和中断损耗。普通传输兼容性保持不变。

两端仅写新回执。邀请只经标准输入输出传递，禁止放进回执、公开输出与命令行参数。禁止根据私网地址判定双物理机，也不能将受控响应截断称作 Wi-Fi 实测。先在回环完成对照，再单列物理机实测。

## Compact receive v1 · 单文件断点接收

CLI `receive-compact DEST` reads one invitation on stdin. Repeat it with a fresh
invitation and the same destination to resume. Offer this opt-in in the desktop
receiver in both languages. Mutually exclusive with the sample pause, older
version reuse, move, local copies and offline assembly. Keep all existing modes,
addresses, receipt totals and the sender protocol unchanged. Never silently
switch between compact and ordinary resume for a live checkpoint of the same
file. Reserve a compact destination for its original digest while paused.
Restore that mode from history. Never delete existing checkpoints to save space.

The receiver owns one random private temporary file on the destination volume
per absolute path and source SHA-256. Use verified writes at final offsets,
request sparse storage where supported and persist progress only after sync.
On retry read and rehash saved blocks, including the short last block. A hole
without a committed block is missing even for all-zero content. Reject a changed
file identity or extra hard links. Verify length and SHA-256 from disk before
publishing without overwrite. No second full assembly file. A pause or failed
write must leave previously committed ranges available. OS allocation and
metadata overhead vary. No promise of power-loss durability or CoW savings.

On 2026-12-27 we checked [Syncthing temporary files](https://docs.syncthing.net/users/syncing.html)
and [rsync in-place updates](https://download.samba.org/pub/rsync/rsync.1).
Both address reuse. Our comparison changes only this receiver's staging mode on
the same bytes. Compare ordinary and compact with identical 128 MiB content over
loopback, isolated 132 MiB tmpfs, ledger elsewhere. Require actual ENOSPC on
ordinary assembly and a verified compact recovery after a process stop.
Separate the volume limit from observed allocation. Retain a local interruption
and corruption check across platforms. No network speed or physical LAN claim.

命令 `receive-compact DEST` 从标准输入读取邀请。中断后用相同目标和新邀请再次选择
单文件模式。桌面中英双语可选。与旧版复用、试用暂停、迁移、副本和离线拼装分开。
原模式及发送端协议不变。按目标路径和源文件摘要记录临时文件身份，按偏移写入，
同步成功再登记。重开时复核每个已登记块，不能把未写入的零洞计作复用。拒绝替换文件
及多重硬链接。读盘检验总长和摘要后才能发布，绝不覆盖目标或删除旧版断点。
比较同一 128 MiB 文件在 132 MiB 独立内存盘上的普通拼装与单文件续传，另测强退和
损坏。空间限额、实际分配量和网络载荷分别记录。保留元数据余量，不承诺断电恢复。

## Compact measurements · 单文件空间与完整性测量

Compare measured Linux ENOSPC and successful completion at the same capacity,
executable and source. Keep the saved, allocated and reused amounts separate.
Use the [PR build](https://github.com/zaki-zzz/LanMend/pull/6) and its merged
tree as separate runs. Recalculate synthetic content hashes from the fixture
and check Windows, Linux and macOS restart receipts against the binary used for
each field trial. Include unfavorable scheduling outcomes and exact run URLs.

The Windows scale case uses an independent synthetic input of 10 GiB plus
65,537 bytes. Concatenate 2,560 outputs of SHAKE128 with 4 MiB per little-endian
uint32 index starting from zero, then the first 65,537 bytes for index 2,560.
Terminate only the test receiver at 2 GiB of reported progress. Alter one
registered block, offer the same file with a new certificate and check the
entire published file. Record the actual number of committed ranges.
Measure the file twice with [GetCompressedFileSizeW](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-getcompressedfilesizew)
on NTFS. The two measurements do not identify peak free-space needs. Preserve
the distinction between a file's logical size and the bytes allocated on disk.
The fast replay checks accounting against the recorded digest. Full input
regeneration and transfer are separately invoked and excluded from that timer.
Source and nearest prior work reviewed 2026-12-27, see Compact receive v1.

Linux 限额对照使用同一程序、同一份数据及容量。三平台强退与双端回执按程序摘要对应。
合并前后分别存档。Windows 大样本长 10 GiB 加 65,537 字节，在进度达到 2 GiB 时
终止本次测试的接收进程。改坏一段后用新邀请续传，核对登记区间、成品内容及文件身份。
强退和完成时分别读取 NTFS 分配量，未测峰值。快速复算仅复核账目与存档摘要。
重新生成整份样本、启动传输需单独执行。所有网络试验均为单机回环。

## Orphan handoff v1 · 丢失账本后的跨系统救援

Prior work checked 2026-12-29. [rsync](https://download.samba.org/pub/rsync/rsync.1)
can use an alternate basis and [desync](https://github.com/folbricht/desync)
already supports seeds. Test an existing LanMend path. Can a copy of a stopped
compact file serve as the sole donor on a clean OS after a bit flip, without
its SQLite ledger, original path, invitation or machine identity?

Use the first 32 full blocks and a 65,537-byte tail of the Windows scale
generator (134,283,265 bytes). Kill only the isolated compact receiver at
32 MiB reported progress or later. Copy the stopped stage exactly and flip
bit 7 of the first byte of the lowest committed 4 MiB block in the copy.
Preserve all bytes, including any unregistered writes. Record committed
indices separately from intact blocks. Never use those indices to repair.
Transfer only the synthetic donor and a public measurement record via
[job artifacts](https://docs.github.com/en/actions/tutorials/store-and-share-data).

Compare ordinary receive into an empty directory and salvage with only
this donor in separate fresh profiles. Require SHA-256 readback, unchanged
donor, no checkpoint credit, refusal one byte below the quote, exact-cap
success and a zero-filled negative control. Count file content, chunk map
bodies per scan and the separate donor copy size. On Linux measure rsync
literal and matched bytes with the same donor, forcing delta computation
and bypassing size/time shortcuts. Retain unfavorable results. No protocol
or ledger changes. Each transfer runs on loopback. No physical LAN, total
traffic, time or storage advantage follows. Fast replay checks the receipts
and fixture, while live runs require the source build and scratch space.

仅用合成数据。接收进度达到 32 MiB 后强退测试进程，复制单文件断点并翻转副本中
首个已登记完整块的一位。保留未登记写入，分开核算账本和实际完整块。各系统在独立
空环境中对照全量接收、仅凭副本抢救和全零副本。低一字节须拒绝，恰好够用须成功。
校验成品及副本摘要，Linux 同时对比 rsync 增量模式。搬运副本、文件内容、分块清单
分别计量。系统间通过作业附件交接，每次传输均为本机回环，不代表双物理机或无线断流。

Freeze the successful Linux observation from [the first trial](https://github.com/zaki-zzz/LanMend/actions/runs/52441090143)
as a second control. The macOS wrapper exited before verification. For this
fixed case regenerate the exact donor from the recorded block prefixes, verify
its digest, then repeat the live receive with `python -I -B checks/orphan_trial.py EXE`.
Do not pool regenerated donors with handoffs of a freshly interrupted file.
The offline aligned-byte check applies only to these fixtures.

另保留首轮成功的 Linux 回执。该轮 macOS 在复算前因脚本兼容性中止。固定对照从
记录重建并验明副本，再启动真实收发。重建样本和新强退交接分开记录，同位置核算
仅适用于这些样本。

In the fixed live replay also swap full blocks 1 and 2 (zero-based) in a
second synthetic copy. Check both moved ranges against the original target.
An aligned comparison misses 8 MiB. Require the same quote, actual payload
and output hash across both orders. This tests lookup away from the original
offset. It does not establish a unique path for repeated chunks.

固定实测另造一份副本，交换编号 1 和 2 的两个完整块。核对换位前后内容。
同位置比较会漏计 8 MiB。实测预览、接收量和成品摘要须与原顺序相同。

For the hosted archive require one Linux origin, a shared donor digest,
three recipient OS records and the same receiver binary in both trials on
each OS. Require the Linux rsync control for the fresh interruption. Replay
the fixed donor and rebuild the swapped file digest independently. The
focused command is `python -I -B checks/handoff_report.py`. It checks stored
observations offline. The reported byte counts exclude moving the donor.

归档校验要求同一来源与副本、三种接收系统、Linux 增量对照，每个系统两轮使用
同一程序。离线命令重建换位摘要并核对回执，传输量不含搬运副本的成本。

Runner coverage (2026-12-29). Keep the archived macOS arm64 receipts tied
to their original revision. After two [unassigned arm64 jobs](https://github.com/zaki-zzz/LanMend/actions/runs/52442497089),
use a [standard Intel Mac](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
for automatic field and handoff checks. Manual dispatch retains macOS arm64.
Only the runner changes. Both lanes must execute all controls.

原始 macOS ARM 回执保留并绑定原版本。自动检查使用标准 Intel Mac，手动触发
保留 ARM。两种架构执行相同控制组，未获分配机器的任务不计入通过次数。

## Sparse page recovery · 局部损坏的细分抢救

On branch feature/sparse-page-recovery, add opt-in CLI commands
`plan-salvage-fine` and `salvage-fine` with the same arguments, receipt,
stdin invitation and file-byte approval as their ordinary counterparts.
Leave ordinary salvage, compact, desktop, discovery and ledger formats intact.
Use the existing trusted channel. Skipped requests can reveal matches.

Only refine missing FastCDC chunks in mixed blocks. Try at most two
missing chunks per 4 MiB block and at most two local alignments inferred
from matching chunks. Verify 4096-byte pages relative to the chunk start,
including a short final page. A map contains only consecutive SHA-256 digests.
Use GET /salvage/v2/pages/{i}/{j} and /salvage/v2/data/{i}/{j}/{bits}
for block and chunk indices and a nonempty selection, increasing page order.
Encode selections as hex of exactly ceil(page count / 8) bytes, low bit
first within each byte, unused bits zero. No arbitrary file offsets.
Bound each map to 8192 bytes and each payload to 1 MiB. Include every
successful map body in MapBytes per scan. Recheck local data before use,
every reconstructed chunk and the final file. A failed refinement request,
changed input or insufficient budget never expands the reviewed payload.

Compare both modes on the exact orphan-reference.json donor, a moved
block case and a zero copy over real loopback. Require lower file payload
on the damaged donor, rejection at one byte below it, exact-budget success
and unchanged donor and output digests. Report both planning scans,
the separate rsync literal reference and cases with no gain. No total
traffic or latency claim. Run Go tests, the focused live trial and a clean
`python reproduce.py` under 180 seconds for the offline numeric evidence.

仅 CLI 主动选择细分模式。沿用邀请、审批和回执，在部分可复用的块中最多核对
两个缺失片段，每段最多试两个已有对齐位置。页以片段起点为准，末页按实长。
清单按次单列，失败不扩大下载。对照固定损坏副本、移位与全零副本，少一字节
拒绝，刚好够用须成功，核实成品和原件摘要。仅测文件正文与清单，保留无收益项。

After the first Windows measurement, add a Linux sensitivity control.
Independently regenerate the exact fixed and swapped donors and use
rsync --copy-dest with a fresh destination, forced delta, identical names
and block size default, 4096, or 1024. Retain all literal counts even
when a smaller block matches or improves on the CLI result.

Windows 初测后追加 Linux 粒度对照。沿用固定副本和换位副本，rsync 使用同名
副本、独立空目标和强制增量，比较默认块长、4096 和 1024 字节。保留全部结果。

The top-level replay compares the Windows fixed donor with and without
page refinement. Keep the older return-to-original comparison in
`basis_return` and retain all historical receipts.

首行对照 Windows 固定副本的普通和细分抢救。原件恢复对照移至 basis_return，
保留所有历史回执。

## Paired block sizes · 相同副本下的块长对照

Pin the hosted page trial at commit 7d5a331e7d72a6f5427b3f977ee05228a0cb66ae
and Actions run 52475147301. The source, fixed donor, reordered donor and
negative control must match the local Windows receipt. Check all six CLI arms
on each operating system, and compare SHA-256 of the binary to the ordinary
fixed trial on the same runner. Count file bytes and per-scan maps separately.
No moving donor bytes, live traffic or speed claim.

Use the actual rsync version and three options on Linux for both donors.
At the assumed default of 11,584 bytes, 4,096 and 1,024 bytes, independently
predict literal counts from complete basis blocks inside unchanged runs.
Report signed residuals. Keep differences if assumptions fail. A byte
model for another page size is hypothetical. Count SHA-256 map bodies at
32 bytes per page, per scan. Debit a damaged page once. Limit the comparison
to page sizes 512 through 65,536 in powers of two, explicitly separating
unsupported choices from the implemented 4,096-byte mode. No protocol changes.

固定三系统试跑及同一份副本，分别核对六组 CLI 回执、对应普通模式程序摘要、
成品和副本摘要及扫描清单。Linux 使用默认块长、4096 和 1024 字节，
按未改区间内能完整容纳的基准块推算字面量并列出残差。页长开销模型只统计
缺页正文和摘要清单，选取 512 至 65536 字节的二次幂。实装页长仅 4096 字节。

## Joining verified pages across copies · 多副本按页合并

Frozen before implementation, 29 December 2026. In fine CLI mode keep
the two-map limit per mixed block, the 4 KiB page size, all wire formats
and the file-byte approval rule. For each of the existing two adjacent
anchor candidates also admit another supplied copy at the same offset
only after verifying the same anchor there. Combine whole verified pages
in stable priority order. Count every page once in its actual source
column. Stage only retained runs. Any change to retained data must stop
before requesting that block's missing payload. No extra map requests.

Test with a 4 MiB source generated by SHAKE-256 of the ASCII string
LanMend join v1. Each damaged page flips bit 0 at byte offset 17 in
that page. A lacks pages 0,1,2,3. B lacks 4,5,6,7 in the primary case,
3,4,5,6 in the shared-hole control and 0,1,2,3 in the identical control.
Use zero-based pages. Compare fine CLI on parent 641747c and current
build using both inputs in both orders. Use a fresh destination and
profile per preview and execution. Check exact file cap, refusal one
byte below positive caps, each copy and final SHA-256, and per-scan
map bytes. Record zero limits literally. Do not count setup, maps or
framing as file payload. No claims about physical peers, speed or
optimality beyond the bounded candidate set.

保持原有单块两次细分、4 KiB 页长、传输格式和文件预算。只在同位置
验证相邻完整分块后才纳入其他副本。逐页取并集，每页只记入实际供方一次。
同一块请求缺页前核对所有本地保留段。用固定样本比较新旧版、交换副本顺序，
另测共同缺页和相同损坏，核对精确预算、少一字节拒绝、清单及内容摘要。

Additional controls, fixed after the Windows pilot. Linux rsync gets
both directories via --copy-dest in each order with default, 4096 and
1024 byte blocks. Linux zsync gets both files via -i and 4096 byte
blocks. Serve only the synthetic target on loopback, counting successful
response body bytes separately from the locally supplied control file.
Recheck all outputs and donor digests. Retain ties and losses. Do not
infer traffic totals or general performance from these content counts.

Windows 试跑后追加 Linux 对照。rsync 和 zsync 都可用两份副本，互换
顺序。zsync 单列本地控制文件大小与正文传输量。保留持平和落后结果。

## Hosted two-copy comparison · 云端双副本对照

The archived control uses revision 8556500 of the 4 MiB trial. Rebuild
the canonical JSON of both CLI runs per host (Linux, Windows, Darwin),
including both donor orders, caps and final digests. Tie each to the
recorded binary fingerprints and the SHA-256 of joined.json. Keep the
artifact IDs and ZIP hashes so a downloaded copy can be checked.

On Linux compare rsync literal data (both --copy-dest paths, three
block settings), zsync response payload (both -i files) and LanMend
file bytes. Pin donor order and output digest for each trial. Report
map bytes per scan and the size of the local zsync control separately.
These are different side inputs. Do not add either to the payload and
call it total traffic. The three hosts repeat one deterministic input.

固定同一目标、双副本摘要与顺序，重建三平台新旧版回执并核对摘要。
Linux 同时核对 rsync 三种块长的新传字节、zsync 返回的正文和成品摘要。
分块清单与本地控制文件单列。三平台使用同一份数据，不增加独立样本数。

## Shifted donor pages · 偏移副本补页

2026-12-31. The parent eaa19669c796288e4b64eaa814f3523f70e5a033
can combine pages across copies at the same neighbour offset. A pilot
on its Windows CLI with the second copy prefixed by 37 ASCII X bytes
left 16,384 bytes missing in both orders. Compare against that parent
using the 4 MiB join fixture above. Run all three damage patterns in
both orders, with and without this prefix. The prefix is outside the
target, never part of the page hashes. Use separate profiles, identical
inputs, untouched donor and output digests, exact file caps and refusal
one byte below each positive cap. Report each donor's credited bytes
and map bytes separately. The first shifted complementary case (A then
B) is the primary comparison. Require a verified drop to zero, equal
per-scan map bytes in both builds, no payload regression in controls,
and replay from numerical receipts with independently regenerated bytes.

Fine mode may retain one additional indexed offset per complete key per
other file when inputs disagree about its position. Keep the original
anchor probes first. For each of at most two neighbours, also try the
first indexed match per copy at its own position. Verify the neighbour
there before trying its translated pages. Deduplicate candidate offsets,
credit each verified page once and preserve the two-map limit per block.
No additional network requests for offsets. No changes to protocol,
ordinary salvage, storage, approvals, or CLI. This adds bounded local
indexing and reads. Repeated matches within a copy, fragmented anchors
and edits between the neighbour and the page can still hide useful pages.

在原双副本样本的 B 副本前增加 37 个 ASCII X，保留无前缀对照。
三组损坏模式各交换一次副本顺序，比较父版本与本次实现。逐页核验，
按实际来源记账，分别列正文量与单次扫描的映射量。每份副本每个完整
分块键至多保留首个匹配位置。只扩展本地精细恢复，不改变协议与预算。
本次只比较该样本的正文量，不推断速度、物理网络表现或其他工具的排名。

On hosted Linux also rerun the existing two-input rsync and zsync
controls with the same prefix on B. Keep both input orders, the three
rsync block settings, and 4 KiB zsync blocks. Match the input digests
to the CLI receipts. Report literals or HTTP bodies separately from
control data. Retain every tie, loss and failed run.

Linux 对照保留两种顺序、rsync 三种块长和 zsync 4 KiB 块。
用摘要核对输入，分别记录正文量、控制文件大小和失败记录。

## Independent neighbour search · 各副本单独定位

Follow-up to 094ba8a (PR 16). The 37-byte case passed. In a subsequent
exploratory Windows trial one of two new targets still needed four pages
for four header lengths in both orders. Its companion's first useful
complete chunk was the fourth one. Its second chunk contained the right
bytes but did not appear as a complete FastCDC chunk in that companion.

Keep the original two shared probes first. Per side in this same block,
walk outward to find the nearest available matched or separately indexed
chunk for each donor. Try at most one extra candidate per side and file,
including existing shifted-neighbour probes in that limit. Reverify each
alternate neighbour at its own offset before using any of its pages.
Keep the original per-block two-map cap, byte approval, original source
attribution for already covered pages, final digests and wire format.
Allow missed matches when no suitable indexed neighbour exists or its
inferred alignment fails. Count index lookups separately from file reads.

Use 4 MiB SHAKE-256 targets of ASCII "LanMend offset holdout N", N in
1 through 4. Cases 1 and 2 informed this change. Cases 3 and 4 are
new checks fixed before inspection. Keep A's bad pages 0 through 3
and B's pages 4 through 7, flipping bit 0 at byte 17 of each page.
Prefix only B with the first H SHAKE-256 bytes of ASCII "LanMend header v1".
H in 0, 1, 4095, 4096, 4097, 65536, 108783, 108784, 1048576, 4194303,
4194304, 4194305. Cross both orders with both builds. Compare against
094ba8a on the exact same files using new TLS profiles. Check copy
credit, received bytes, original and final digests, map bytes, exact
budget and refusal one byte below positive limits. Primary regression
is N=1, H=65536, A then B. Report all controls including misses and ties.
Require no payload or map regression on this matrix. These are repeated
conditions on four synthetic files. No independent-user or speed claim.

第一、二份文件已知，第三、四份在运行前固定。比较同一版旧程序和新程序，
每份文件 12 种前缀长度、两种输入顺序，分别核对正文和映射量。各副本在
块内向左右单独寻找完好参照，原先的同位置探测优先。每份每侧最多再试一个
位置，仍须验证完整邻块、复用页和成品。索引查找会增加，不增加协议请求。
保留所有相同或失败结果，不由此推断真实文件分布。


Archive the previous 094ba8a run separately. Rebuild the hosted CLI
receipts from each host's two binary digests and compare the canonical
JSON digests. Match the Linux alternate inputs, output SHA-256, block
choices, literal accounting and zsync control bytes against the shifted
CLI cases. This comparison uses the 37-byte fixture only.

保留上一版三系统回执的独立核验入口。Linux 对照使用 37 字节前缀，
与本轮四目标前缀长度实验分别计数。

## Finding a copy without a matching neighbour · 没有完好邻块时定位副本

2026-12-31, branch feature/bridge-pages. Base d607000bfe9f59e77fee968843ed5a7a01c6bd36.
The original negative control TestOffsetNoIntactAnchorTLS still fetched
16,384 bytes in fine mode. Keep the previous probes and ownership first.
If a refined chunk is only partly recovered, a copy with no indexed neighbour
can be searched for one retained 4 KiB page. Pick a full verified page nearest
the middle full-page index (lower on ties). Use its actual location in
the contributing file as the centre. Look once within ±131,072 bytes
in each unanchored copy. Reject absent and non-unique occurrences, including
overlaps. Each candidate position only proposes an alignment. Retain a
missing page only after its own existing map digest matches. Check retained
data again at staging, the completed chunk and the final output as before.
A stale indexed reference is not an excuse to rescan that copy.

One extra window of at most 266,240 bytes and at most one extra chunk read
per unanchored file per partly retained refined chunk. No new remote calls,
page maps, persistent indexes or CLI flags. Retain the existing two-refinement
limit. Do not change ordinary salvage, receipt fields, desktop or budgets.
[The zsync paper](https://zsync.moria.org.uk/paper/ch02.html) describes scanning
local data with block checksums. [desync](https://github.com/folbricht/desync)
can index multiple seeds. Here the search key is literal verified content
from another local file, restricted to a short window after existing probes.

For Windows loopback compare both source builds in both orders. Target 1
is the original regression, 5 and 6 are additional deterministic files fixed
before measurement. Use SHAKE256("LanMend offset holdout N", 4 MiB), A
damaged on pages 0..3 at +17, B damaged on 4..7 at +17 and at the first
byte of every chunk after the first. B has a SHAKE256("LanMend header v1")
prefix. Primary case target 1, 65536 bytes, AB. Prefixes 0, 65536,
131072, 131073 in each target and order. Two further controls at 65536
per target and order: also damage B page 3 at +17 (shared), or append
211 X bytes after B (trailing). Check 36 paired conditions, including all
ties. Require no additional file or map bytes, every digest, exact-limit
success and a refusal one below each positive limit. An out-of-range
copy can still require all four pages. No speed or physical-network claim.

在已有邻块定位完成后，才允许用一页已验证的完整内容在缺少邻块的副本中
定位。最多向前后各找 128 KiB。位置不唯一就放弃，命中后仍需逐页验证。
原先的两次细化上限、审批上限、协议及成品检查不变。对照旧版和新版，
同样的输入分别交换顺序，正文和映射分开计。计入全部平局、失败和额外读取。

Repeat the 36 comparisons in fresh hosted Windows, macOS and Linux jobs,
with base d607000 and current source. Independently rebuild each receipt.
On Linux use both donors in both orders for each condition. Compare file
bytes to default, 1 KiB and 4 KiB rsync literals with two --copy-dest
directories and to zsync HTTP bodies with two inputs and 4 KiB blocks.
Verify source and donor digests before and after, final outputs, control
file size, request counts and rsync matched bytes. Never pool these jobs
as additional independent inputs. The two existing Linux tools may win.

三系统重复同一套 36 组条件。在 Linux 同时核对两个工具实际读取的输入、
结果和正文量，保留全部对照结果。各任务内部为回环连接，不跨物理主机。

## Replay three hosted copies of the same page-search trial

Keep one reference for each OS and the raw Linux control counters. Rebuild
the 72 CLI receipts from deterministic files and the recorded pair of
binary hashes on each host. Check the exact canonical bytes against the
archived SHA-256 values. When supplied, verify the original ZIPs and match
each selected entry byte for byte. Pin the job, revision and host metadata.
Reject an incomplete run, mismatched counters or a changed donor.

For the 36 conditions report fewer, equal and greater file bytes for
the new CLI against each Linux control. Count zsync control bytes and
LanMend map bytes separately. Each comparison uses a distinct definition
of file content (LanMend payload, zsync HTTP body, rsync literals).
Keep all ties and losses. Repeated OS runs share inputs. Never add them
to the number of distinct files.

按三系统各自的构建摘要重建并核对回执，可选核验完整 ZIP。每种 Linux
对照各报少传、持平和多传的条件数，单列控制文件和映射。同一批三份文件
在不同操作系统重复，样本数仍为三。

## Does the placement of four damaged pages change recovery?

Freeze before running this follow-up. The earlier contiguous 65,536-byte
prefix rows suggested comparing isolated pages. Reuse targets 1, 5 and 6,
A and B in both orders, with that same prefix and the same corruption in
all later chunks of B. Within pages 0..7, flip byte +17 of exactly four
pages in A. Flip that byte in the other four in B. Use A page sets
{0,1,2,3} (run), {0,1,4,5} (pairs) and {0,2,4,6} (single). Compare all
18 conditions, including the six repeated run controls. These reuse
known targets and are an exploratory test of placement, not a holdout.

Measure fine CLI file bytes and map size, zsync HTTP bodies and local
control size for 4096 and 1024 byte blocks with both seed files, in a fresh
directory per tool and condition. Use loopback on hosted Linux. Validate
source and both seed hashes before and after and verify each output.
Record actual `Hash-Lengths` and block sizes. Test whether isolated
surviving pages affect the two block sizes differently. Preserve
negative or inconclusive results. This does not measure total traffic,
speed, production incidence or independent operating systems.

追加实验固定文件头、坏页数和每页损坏的位置，比较连续四页、两段两页和
交替单页。两个副本交换顺序，zsync 测 4 KiB 和 1 KiB 两种块长。原有文件
重复使用，六个连续损坏条件也重复使用。这是对照结果启发的探索，记录全部
结果，不将其当作独立样本。

## Damaged page explorer

Store the raw Linux placement.json bytes from run 52857295037 and verify
the archive, build, inputs, output digests, order and byte accounting.
Regenerate the explorer's embedded table from both archived experiments.
Require the 65,536-byte continuous controls to agree across runs on
CLI and zsync 4 KiB file bytes and input hashes. The three placement
patterns use the new job. The radius and shared-gap controls use the
previous host job. Leave the missing 1 KiB cells explicitly unmeasured.
Keep file bytes separate from the local control and map sizes.

The single HTML file works offline with the same data in Chinese and
English. Show the first eight pages only, distinguish damaged and usable
pages with text, and mark each output page's actual source. Restrict the
display to measured conditions, never interpolate.

页面展示两轮已测条件。表格由原始回执复算，交叉检查两轮重复条件。
标出每页来源及未测量的对照，正文量和本地控制文件、映射分别展示。
切换语言时保留样本、条件和副本顺序。

Opening another measured link in the same tab must produce the same language,
condition, sample and copy order as a fresh load. Back and Forward between
these links must restore their views. Keep the existing defaults for missing
or unknown fields (en, single, 1, ab) even after a different selection.

同一标签页打开另一条实测链接时，语言、条件、样本和副本顺序须与首次
打开一致。前进、后退应恢复对应视图。缺失或无效的字段分别使用现有
默认值 en、single、1、ab，不能沿用上一次选择。

## Release archive prefixes · 发行包片段的互补损坏

2026-12-31. The [earlier 18 conditions](checks/SHARED-PAGE.md) used
three placements on synthetic files. The [zsync specification](https://github.com/cph6/zsync/blob/master/SPEC.md)
describes consecutive block matches. Test a prediction of the exact
missing pages for a particular zsync build, including cases where the
prediction fails. This is a new measurement on fixed release files, with
no new recovery algorithm.

Before running, fix the first 4 MiB of **each** [Beta 8 archive](https://github.com/zaki-zzz/LanMend/releases/tag/v0.1.0-beta.8).
Treat compressed bytes as opaque. Copy A is the full prefix. Copy B is
65,536 X bytes followed by the first 1 MiB of the same prefix. Choose
four of the first eight 4 KiB pages. Toggle bit zero at byte 17 within
each selected page of A and each complementary page of B, before adding
the header. Check all 70 choices in both input orders, 420 conditions.
Preserve donor hashes. Use the fine CLI at its predicted cap and verify
the recovered SHA-256. Compare zsync with 4 KiB and 1 KiB blocks using
two local inputs, local control files and a loopback range server.

For 4 KiB, predict a page is requested exactly when the copy that still
has it has no intact immediate neighbour there. Page zero has no previous
neighbour. Page eight is intact in both copies. For 1 KiB predict no file
bytes, since each intact first subblock has its following subblock. Predict
zero CLI file bytes. Record actual requested intervals, file bytes, control
file sizes and CLI map bytes separately. Compare both the page sets and
counts. Do not count multipart framing in file bytes. No claim about
total traffic, whole archives, natural damage or two physical computers.

预先固定三种发行压缩包各自的前 4 MiB。A 保留全部片段，B 只保留前
1 MiB 并加 64 KiB 文件头。八页中各坏四页，损坏互补，遍历全部 70
种位置和两种顺序。分别统计实际请求区间、文件字节、控制文件与页表。
用有无相邻完好块预测 4 KiB 对照的缺页，保留反例。真实字节内容与
人为损坏分开说明，所有传输只在单机回环上进行。

The frozen input manifest records 423 different SHA-256 digests for the
three prefixes and their 420 damaged copies. Run
`python -IB checks/release_design.py --archives DIR` with the three Beta 8
files in DIR to rebuild these inputs. With no arguments the script checks
the manifest and counts the predicted missing pages. For each archive,
the frequencies for 0 through 7 pages are 10, 16, 14, 16, 6, 6, 0 and 2.
Only the Linux experiment can tell whether the actual byte ranges agree.

输入清单包含 423 个不同摘要。传入发行包目录可重建全部样本。不带参数
时只检查清单和预测分布，实际请求区间单独记录。

Run `zsyncmake -Z` on all prefixes to enforce the opaque byte rule. In
[the first run](https://github.com/zaki-zzz/LanMend/actions/runs/52892958009)
the ZIP jobs ran but both gzip slices failed at the first control file.
The [manual](https://manpages.debian.org/testing/zsync/zsyncmake.1.en.html)
describes automatic gzip handling and the raw-byte switch. Keep all three
inputs, both block sizes and every prediction unchanged.

首轮两个 gzip 片段在生成控制文件时失败。所有样本统一禁用自动解压，
用压缩字节本身核对，完整重跑三组。

Replay the three original Linux JSON receipts and 140 separate Windows
CLI observations on the ZIP prefix. Keep the original input order when
checking per-copy credit. On each archived Linux run, compare the exact
multiset of returned 4 KiB file intervals against the prediction, including
the multiplicity of repeated downloads. Count a mismatch even when the
bytes sum to the right number. Keep the Windows repeat out of the 420.
Bind each raw JSON entry to its recorded archive and source digest.

按原始副本顺序核对每次复用量。逐页核对实际下载的位置和次数，即使
总字节相同也检查错页。Windows 重复实验另计，不扩大 420 种条件。

Expose all 420 rows in release-pages.html. Fragments use language,
archive, damaged A indices and input order, e.g. #zh/windows/0246/ab.
Invalid fields independently default to en, windows, 0246, ab. Preserve
other fields during navigation and support history. Mark every returned
4 KiB page from recorded intervals and report both zsync settings, file
bytes, metadata sizes and credit attributed to A and B irrespective of
input order. Verify the embedded projection against every receipt.

离线视图按语言、发行包、A 的坏页和输入顺序定位。缺失字段独立回落
到默认值。按实际区间标记下载页，交换顺序时仍按原副本显示复用量。

## Portable fine CLI trial · 精细恢复实跑包

2027-01-01. Package the existing [two-copy search](checks/SHARED-PAGE.md)
separately from [Beta 8](https://github.com/zaki-zzz/LanMend/releases/tag/v0.1.0-beta.8).
The desktop archives predate this CLI feature. Keep VERSION, the desktop
trial and its invitation format unchanged. Distinguish this kit by its
fine-cli-1 label, source commit, operating system, architecture and binary
SHA-256. Publish only packages tested after extraction on matching hosts.

Use target 1 from bridge-win.json, A first. Freeze these pairs of
(B header bytes, B damage) and expected file bytes before packaging.
The plain 65536, shared 65536, plain 131072 and plain 131073 conditions
must give 0, 4096, 0 and 16384 bytes. Each preview uses 2936 map bytes.
Compare both donor credits, the complete output digest and unchanged
input digests with the archived trial. Require exact-cap success and
refusal one byte below each positive cap. Exercise both CLI endpoints
on loopback in fresh temporary profiles. Retain the measured comparison
with d607000 as the baseline in the offline replay. Do not count these
reruns as additional files or as physical two-machine trials.

单独发行精细恢复命令行试跑包，保留桌面版版本和双机流程。按构建提交、
平台和二进制摘要区分。解压后用同机回环实跑一个合成文件、四种损坏或
偏移条件，核对每个副本的复用量、每次扫描的映射表字节、限额和最终文件。
零文件补传仍需清单、映射表和协议通信。

Both the demo and its packaging step emit UTF-8 on redirected stdout,
including on a Windows host whose default pipe encoding is CP1252.
实跑和打包环节重定向输出时均保留中英文回执。

### Fine CLI 2 · 从文件尾对齐

Keep the 128 KiB search and every existing local match first. For an
unanchored copy with **zero** matches in that window, allow one more
hypothesis when the two file sizes differ by more than 128 KiB. Align the
retained full page at the same distance from EOF in both copies. Require
a complete in-bounds candidate chunk and exactly one occurrence in that
chunk, at the predicted position. Reject ambiguous windows and read
errors. Verify each replacement page against the sender's map and retain
the existing staging and final digest checks. No protocol changes.

Per eligible copy and chunk, read at most the old window plus one chunk.
Some misses now cost one extra local chunk read. Changes at the other end
of a copy can defeat this heuristic. No full-file alignment guarantee.

Compare 6a41b1b (fine-cli-1 source tree) and the new CLI on the unchanged
bridge_trial.py grid, targets 1, 5 and 6, both copy orders. For a 131073
byte header with unchanged suffix length expect 16384 to 0 file bytes,
and ties for the five other conditions. Check both donor credits, map
bytes, exact and one-below positive caps, unchanged inputs and output
SHA-256. Archive 72 receipts in checks/end-win.json. Keep prior receipts
immutable. For fine-cli-2 expect 0, 4096, 0, 0 file bytes on the four
trial conditions above. Desktop archives remain separate.

旧窗口无匹配且两份副本长度相差超过 128 KiB 时，按距文件尾的字节数
推算一个位置。仅接受完整候选块内唯一且位置吻合的整页，逐页复核摘要。
窗口有多个匹配或读取异常时跳过。单副本单块最多读一次窗口和一个候选块，
部分未命中场景会多读一块。尾部长度改变可能让推算失效。对照沿用三份
合成文件、六种条件、两种副本顺序。命令行第二版不更改桌面发行包。

For CLI 2 check every listed package digest before the live trial and
require the executable, metadata, trial, fixture sources and receipt to
be listed. The local manifest checks extraction integrity. It does not
authenticate the publisher. Keep the Linux tool comparison keyed by file,
prefix, condition and order. Identify archived controls separately.
实跑前检查随包清单和必要文件。摘要可检查解压完整性，无法认证发布者。
按样本、偏移、损坏方式、顺序配对对照，标明历史记录的来源。
