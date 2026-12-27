# Multi-source recovery · 多来源抢救

A 256 MiB transfer stopped at 128 MiB. One local file held MiB 120–192. A second held MiB 188–240. On Windows loopback the receiver saved the file to another volume after receiving 16 MiB of file content. It verified the final SHA-256 and left the original checkpoint and both copies intact.

256 MiB 文件传到一半时中断。第一份副本包含第 120 至 192 MiB，第二份包含第 188 至 240 MiB。Windows 本机回环实测在另一个卷上恢复了整份文件。区间左闭右开。

| Source / 来源 | Available / 原有 | Used once / 实际计入 |
|---|---:|---:|
| Checkpoint / 原断点 | 128 MiB | 128 MiB |
| Copy A / 副本 A | 72 MiB | 64 MiB |
| Copy B / 副本 B | 52 MiB | 48 MiB |
| Network / 网络 | | **16 MiB** |

[Windows receipt / 实测回执](salvage-move-win.json) · [Reproduce on two volumes / 跨卷脚本](salvage_move.py)

## Desktop · 桌面端

Build both peers from [current source](IDENTITY.md). The published Beta 7 package has no recovery map service. On **Receive**, paste a fresh invitation and choose an unused destination or the same path as a paused job. For a move, start at **History → Refresh → Save elsewhere**. Select **Local copies → Add a local copy** for each file, then **Apply → Review recovery**. Check the destination, digest and byte counts. Cancel to leave the job untouched. Press **Receive** to proceed.

请在两端使用[新版源码构建](IDENTITY.md)。Beta 7 没有分块清单服务。进入**接收**，粘贴新邀请，选择未占用的目标或原暂停路径。若需换盘，从**历史 → 刷新 → 换位置续传**进入。打开**本地副本**，逐份添加文件，选择**应用 → 核对抢救方案**。核对路径、摘要和待传量后再点**接收**。取消预览不会创建接收任务。

Select up to eight regular files, 256 GiB total. Keep them available. Selection stays in this window. Use only with a trusted sender. File paths and local hashes stay on the receiver, but the choice of requests can reveal which data is present. Ordinary transfers still accept old peers. A missing recovery map stops this mode. Clear the list to choose an ordinary transfer explicitly.

最多选八份普通文件，合计不超过 256 GiB，恢复期间请保留原件。所选路径只在窗口内存中保留。本地路径与摘要不发送，但对端能从请求推测已有内容。仅限可信发送方。缺少分块清单时本模式会停止。清空选择后可主动改用兼容旧版的普通传输。

## CLI · 命令行

From the destination machine, pipe the invitation on stdin. Both commands need a live sender. Use the returned Sum and Received values for the second command. Omit `--from OLD` when staying on the same path. The example uses PowerShell and prompts privately for the invitation.

在接收端通过标准输入传入邀请，两次命令都需要发送端在线。第二次使用预览返回的摘要与文件字节上限。原路径续传时省略 `--from OLD`。下例使用 PowerShell 7。

~~~powershell
$invite = Read-Host "Invitation" -MaskInput
$app = "./desktop/LanMend.exe"
$copies = @("--from", "C:/transfer/old.bin", "C:/copies/a.bin", "D:/copies/b.bin")
$plan = $invite | & $app plan-salvage D:/transfer/new.bin @copies | ConvertFrom-Json
if ($LASTEXITCODE) { throw "Review failed" }
$plan
# After checking the digest and file byte limit, run the following command.
$invite | & $app salvage D:/transfer/new.bin $plan.Sum $plan.Received @copies
~~~

Each command rescans. A changed target digest or a higher payload requirement fails before file data. The approval applies to file content only. The invitation, manifest, chunk maps, HTTP/TLS framing, retransmissions and failed attempts cost additional network bytes. MapBytes counts chunk map bodies for one scan. Existing verified blocks survive interruption. Space for checkpoint blocks and final assembly is still required.

每次命令重新扫描。目标摘要不符或需要更多文件字节时，在下载内容前拒绝。上限只覆盖成功接收的文件内容。邀请、清单、HTTP/TLS、网络重传和失败尝试另计。MapBytes 为一次扫描的分块清单正文。已校验断点可在中断后继续使用。磁盘仍需容纳断点和成品。

## Measured comparison · 实传对照

[Six new loopback fixtures](salvage-win.json) use identical input bytes for ordinary receive to a fresh destination and recovery with seeds. Each output was checked against its source. The ordinary receiver has no seed input. The no-match case spends extra map bytes and saves nothing.

[六组 Windows 回环实测](salvage-win.json)分别以相同源文件进行普通接收与带副本抢救，接收端逐个核对成品。普通接收使用空目标，无法指定副本。完全不匹配时，多来源方式多传清单，没有节省内容字节。

| Case / 情况 | Ordinary / 普通 B | Recovery / 抢救 B | Map / 清单 B |
|---|---:|---:|---:|
| Insert one byte first / 首部插入 | 16,777,217 | 140,501 | 576 |
| One damaged bit / 翻转一位 | 16,777,216 | 325,867 | 612 |
| Overlapping copies / 重叠副本 | 16,777,216 | 0 | 0 |
| Two shifted copies / 两份错位副本 | 16,777,216 | 0 | 1,116 |
| Unrelated seed / 无匹配 | 16,777,216 | 16,777,216 | 2,232 |
| Repeated zeros / 重复零块 | 16,777,216 | 0 | 0 |

The separately metered [original lab input](cdc-lab/README.md) uses another byte sequence. The sender in TestSeedLabTLS returned 371,463 payload bytes in one call and 504 bytes of chunk maps. On that input rsync recorded one literal byte in the archived comparison. The two Windows volumes are partitions on one disk. These tests do not measure physical LAN throughput or disk savings.

另用[原实验输入](cdc-lab/README.md)在发送端独立计数。该样本与上表内容不同。一次文件请求发出 371,463 字节，另读清单 504 字节。此前同输入 rsync 仅报告 1 个新传字节。两个 Windows 卷位于同一物理硬盘。本次未实测双机网速或磁盘节省量。

~~~sh
python reproduce.py
go test -tags cli -count=1 -v -run TestSeed .
python checks/salvage.py ./desktop/lanmend
python checks/salvage_move.py ./desktop/lanmend
~~~

For the two-volume test add `--checkpoint-parent C:/temp --destination-parent D:/temp` with existing writable directories. Scripts use only temporary children. The first command replays receipts with Python 3.10+ and no network. The other commands run real loopback transfers.

跨卷测试可加上述两个目录参数并使用对应平台的程序路径。第一条命令只用 Python 3.10 以上标准库离线核对回执。其余命令会实际传输。

## Protocol and prior work · 协议与相关工作

Checked 2026-12-27. [desync](https://github.com/folbricht/desync) supports multiple seeds. [zsync2](https://github.com/AppImageCommunity/zsync2) uses local copies and HTTP range downloads. [FastCDC](https://www.usenix.org/conference/atc16/technical-sessions/presentation/xia) supplies the chunking method. We reuse [jotfs/fastcdc-go v0.2.0](https://github.com/jotfs/fastcdc-go/tree/v0.2.0) with an [adapter for in-memory cuts](cdc-lab/third_party/fastcdc/lanmend_cut.go) under the [included license](cdc-lab/third_party/fastcdc/LICENSE).

LanMend preserves the 4 MiB checkpoint format. It indexes whole blocks and FastCDC pieces within each block. After a match it tests the next aligned range at the inferred offset. For other blocks a pinned request to `/salvage/v1/map/{i}` returns up to 64 records of big-endian uint32 length and 32-byte SHA-256. Minimum, target and maximum are 64, 256 and 1024 KiB with normalization 2. The final piece may be short. A request to `/salvage/v1/data/{i}/{bits}` uses a nonzero hex mask, least significant bit first. Selected pieces arrive in ascending order. Recheck local and downloaded bytes, the 4 MiB block and the entire output. No automatic switch to a full download.

多种子与内容分块已有先例。这里保留原有 4 MiB 断点，每块内重新分界，以推算的偏移尝试下一块，每次都验摘要。缺失块的清单含最多 64 项长度与 SHA-256。接收端用十六进制掩码选择缺失片段，低位对应前面的片段。最终还要校验断点块与整份文件。
