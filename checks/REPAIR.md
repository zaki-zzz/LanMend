# One bad byte in a saved block

[中文](#中文) · [Receipts](repair-win.json) · [Independent replay](repair_replay.py) · [Scope](../SPEC.md)

The [guest restart trial](RESTART.md) found that one damaged byte cost an
extra 4 MiB on each of three restarts. Could an interrupted transfer
supply its own repair data, without an extra copy of the file?

We tested that question separately on one synthetic 8 MiB file over Windows
loopback TLS. We kept block 1 intact and varied block 0. Both commands used
the same executable, the same read-only source checkpoint and different
empty destinations. The numbers below count file content. Maps are extra
response bodies per scan. Preview, a rejected budget and execution each
scan again. Both methods also exchange a manifest and protocol messages.

| Saved block 0 · 旧块 | resume-from (B) | repair (B) | Maps/scan · 每次映射 (B) |
|---|---:|---:|---:|
| First byte flipped · 首字节改动 | 4,194,304 | 4,096 | 3,096 |
| Intact · 完好 | 0 | 0 | 0 |
| Missing · 缺块 | 4,194,304 | 4,194,304 | 0 |
| One byte short · 截短一字节 | 4,194,304 | 4,194,304 | 0 |
| Zero-filled · 全零 | 4,194,304 | 4,194,304 | 6,232 |

One win and four ties on payload. The zero-filled block costs more in
maps without saving any content. All ten outputs matched the original
SHA-256 and the old blocks were unchanged. Each positive repair quote
was rejected at one byte under budget. A short block is deliberately
ignored. These fixtures cover neither Wi-Fi, end-to-end speed nor a
second physical computer.

## Try it

From a source checkout with Python 3.10+, run the offline check in a few
seconds. It reconstructs the bytes, FastCDC boundaries, page costs and
checkpoint hashes, then checks all five stored comparisons. The full
repository check is `python reproduce.py`.

```sh
python -IB checks/test_repair_replay.py
```

For new transfers, install the Go version in [go.mod](../go.mod) and a C
compiler for SQLite. Build this revision. Beta 8 and the original fine CLI 2
kit predate these commands. Use `lanmend.exe` on Windows.

```sh
go build -trimpath -tags cli -o lanmend .
python -IB checks/repair_trial.py ./lanmend
```

The trial uses temporary profiles and a local sender. For an interrupted
ordinary transfer, give each command a fresh invitation on stdin. OLD is
the original **destination path** on this receiver, even if no final file
exists. NEW is an unused path on a volume with room for staging and assembly.
Use the full digest and the approved file budget in bytes from your preview.
Never publish the invitation.

```text
lanmend plan-repair OLD NEW
lanmend repair OLD NEW SHA256 MAX_BYTES
```

Only use a trusted sender. Requested ranges reveal local matches. The
ledger identifies checkpoints by destination and file digest. Verified
whole blocks count once. An equal-length damaged block has a known offset,
so it needs no neighbour to locate the corresponding bytes. Compare
FastCDC chunks in place, then check pages in the first two mismatching
chunks longer than 4096 bytes. Page zero starts at each chunk boundary.
For the first row the map cost is 14 × 36 + 81 × 32 = 3,096 bytes.

The preview counts whole blocks in `Checkpoint`, salvaged portions in
`Recovered` and new file bytes in `Received`. Execution rechecks local
selections before fetching data for that block. A change cannot increase
the approved request. Repeat the preview if it fails. The old checkpoint
stays available. Compact transfers and unregistered orphan files are outside
this mode.

[rsync](https://rsync.samba.org/ftp/rsync/rsync.1.html#opt--partial-dir)
and [Syncthing](https://docs.syncthing.net/users/syncing.html#temporary-files)
already retain partial downloads. Our comparison is between two LanMend
paths. It measures the effect of using the registered block offset and
the [existing page protocol](FINE.md) together.

## 中文

[虚拟机重启实验](RESTART.md#中文)中，损坏一个字节，三次都要多传 4 MiB。
这次单独测了一个问题，能否直接从旧断点里抢救仍然正确的内容？

在 Windows 本机用同一份 8 MiB 合成文件、同一个程序和同一套旧断点做对照。
第二块保持完好，第一块按表中五种方式处理。前两列是文件正文，末列是
每次扫描的额外映射表。预览、预算拒绝、正式执行都会各自扫描，另有文件清单
与协议开销。十份成品的 SHA-256 全部吻合，旧断点保持原样。四个正预算各少
一字节都被拒绝。全零组没有省下正文，还多取了映射表。结果限于本机回环。

在仓库根目录运行 `python -IB checks/test_repair_replay.py` 可离线重建样本、
分块和缺页费用。实跑按上方命令构建当前源码，再执行测试脚本。Windows 下
将构建输出和调用路径写成 `lanmend.exe`。脚本使用临时配置和本机发送端。

恢复普通传输时，OLD 填原来的接收目标路径，NEW 填未占用的新路径，预留
暂存和拼装空间。两条命令各从标准输入读取邀请。先看预览里的整块复用量、
损坏块内抢救量和正文预算，再填文件摘要和批准的字节上限。只连接可信发送端，
对方可从请求范围推断哪些部分在本地匹配。请勿公开邀请。

登记过的块有固定偏移。对长度正确的旧坏块，按发送端边界逐段核验，最多细查
两个超过 4096 字节的缺失片段。每段页号从自己的起点算，末页按实长计。
本地保留部分一旦改变，当前块停止恢复。整块截短、无账本和紧凑接收各有不同
处理方式。此命令只使用普通接收的已登记断点。
