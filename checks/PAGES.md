# Repair one page inside a damaged chunk

[中文说明](#中文说明) · [Windows measurements](pages-win.json) · [Fixed donor](orphan-reference.json) · [Independent count check](page_report.py)

A transfer stopped with 32 MiB on disk. The receiver lost its database. We changed one byte in a copy of the remaining file. A trusted sender still had the original. Ordinary recovery fetched a 301,300-byte FastCDC chunk again. The new optional CLI mode fetched **4,096 bytes** for that chunk. Both modes still needed the 100,728,833 bytes missing at the end.

## Try it

Build the CLI from this source on **both** peers with Go as specified in [go.mod](../go.mod) and a C compiler. The feature is separate from the desktop UI. To check the measurements offline, only Python 3.10+ is required.

~~~sh
python -IB checks/page_report.py
~~~

For a live loopback comparison use a new output path and 2 GiB of scratch space. On Windows name the executable LanMend.exe in both commands.

~~~sh
go build -trimpath -tags cli -o ./lanmend .
python -IB checks/page_trial.py ./lanmend --out pages.json
~~~

To recover a real file, keep a separate regular copy of the stopped transfer outside the checkpoint directory. Start a new offer of the same source on the trusted sender. On the receiver, adapt these PowerShell 7 paths. Check the source digest with the sender. Only proceed if the file-byte limit is acceptable.

~~~powershell
$invite = Read-Host "Invitation" -MaskInput
$dest = "D:/transfer/new.bin"
$copy = "D:/copies/stopped.bin"
$plan = $invite | ./LanMend.exe plan-salvage-fine $dest $copy | ConvertFrom-Json
if ($LASTEXITCODE) { throw "Review failed" }
$plan
~~~

~~~powershell
$invite | ./LanMend.exe salvage-fine $dest $plan.Sum $plan.Received $copy
~~~

Keep the sender running. The [ordinary command's](SALVAGE.md#cli--命令行) rules apply to additional copies and existing registered checkpoints. The pattern of skipped requests can disclose matches to the sender. If the peer lacks page support, a requested page map fails. Obtain a separate ordinary quote to use the older mode. No automatic upgrade of the file budget occurs.

[Three operating systems and six Linux rsync measurements](REFINEMENT.md) · [三系统回执与六组 rsync 实测](REFINEMENT.md#中文说明)

## What we measured

Each row uses the same 134,283,265-byte target, a fresh Windows profile for each invocation, and a real TLS connection over loopback. Swapping moves whole blocks 1 and 2. The damaged first block stays in place.

| Local copy | Ordinary file bytes | Fine file bytes | Ordinary map per scan | Fine map per scan |
|---|---:|---:|---:|---:|
| Eight blocks, first byte damaged | 101,030,133 | 100,732,929 | 13,140 | 15,508 |
| Same with blocks 1 and 2 swapped | 101,030,133 | 100,732,929 | 13,140 | 15,508 |
| All zero | 134,283,265 | 134,283,265 | 16,704 | 16,704 |

Preview, a separate refusal at one byte below the quote and a successful transfer at the exact limit ran for each cell. The source, output and original copy were checked by SHA-256. A page map adds 74 digests of 32 bytes each. Preview reports one scan. Execution plans again. On unchanged inputs a preview plus a successful receive saves **297,204 file bytes** and adds **4,736 map bytes** across the two scans. The cost of the separate refusal test is excluded. The CLI receipt measures approved file content. A separate [TLS test](../salvage_pages_test.go) meters the server's actual map and payload writes on smaller fixtures.

The earlier [Linux rsync trial](HANDOFF.md) required 100,747,585 literal bytes with its default block size. Block size matters. Run `python -IB checks/page_rsync.py --out page-rsync.json` on Linux to compare default, 4096 and 1024 with the identical fixed and swapped donors. We compare file contents only. These figures omit copying the donor, manifests, HTTP/TLS framing and retries. They do not measure transfer speed or Wi-Fi behavior.

## When it helps

Only blocks with at least one matching chunk can supply an alignment. Try at most the first two unmatched chunks larger than a page per block. The measured build selected one alignment per chunk. Current source can [combine pages from several local copies](JOIN.md). A short final page is charged at its actual length. Keep the reviewed mask fixed. Verify retained bytes before fetching missing pages, then verify the resulting chunk, block and file. On a changed retained page the operation stops. A fully unrelated block gets no page map. An unhelpful alignment can cost map bytes without saving payload.

[FastCDC](https://www.usenix.org/conference/atc16/technical-sessions/presentation/xia), [Suel et al.](https://research.engineering.nyu.edu/~suel/papers/sync.pdf) and [TAPER](https://www.usenix.org/legacy/events/fast05/tech/full_papers/jain/jain_html/index.html) cover content-defined boundaries, adjacent matches and fine subdivision of unmatched content. [rsync](https://download.samba.org/pub/rsync/rsync.1) supports configurable block lengths. We tested the combination of a bounded refinement scan, a local copy after ledger loss and a file-byte ceiling. Source review on 29 December 2026.

## 中文说明

本页为单副本实验。当前源码也支持[多副本按页互补](JOIN.md#中文)。

在同一份中断副本上，普通抢救需要重传 301,300 字节的损坏片段。新命令仅补其中一页，实际下载 4,096 字节。文件尾部缺失的 100,728,833 字节仍需传输。合计少传 297,204 字节正文，每次扫描多 2,368 字节清单。预览和成功接收各扫描一次。交换第 1、2 号完整块后结果相同，全零副本没有收益。

两端从当前源码构建 CLI，保持发送端在线。使用独立副本和新目标路径，按上面的 PowerShell 步骤先预览，核对摘要和文件字节上限后再接收。每个 4 MiB 块最多细查两个未匹配片段，片段按 4 KiB 分页，末页按实际长度计。两侧相邻命中最多提供两个候选偏移。没有可用锚点时不会细查。清单请求失败或复用内容发生改变时停止。只能与可信发送方操作，跳过的请求可能暴露匹配情况。

这是 Windows 本机回环受控实验。成品和副本均核对摘要。六组均验证少一字节拒绝、刚好够用成功。清单、搬运副本、连接和重试成本不能算进正文节省量。历史 rsync 默认块长的结果依赖参数，可用配套脚本在 Linux 复测三种块长。桌面界面保持原模式。
