# Recovery payload · 恢复传输量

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
