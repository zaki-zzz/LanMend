# Same damage count, different downloads

[Open the recorded trial](https://zaki-zzz.github.io/LanMend/release-pages.html#en/windows/0246/ab) · [中文](#中文) · [Original Linux jobs](https://github.com/zaki-zzz/LanMend/actions/runs/52893322845) · [Receipts](release-pages/)

Each of two local copies has four damaged pages among the first eight. Every page is intact in one copy. Can the receiver reconstruct the target without fetching file content?

| Damaged pages in A | File ranges returned for zsync 4 KiB | Bytes |
|---|---|---:|
| [0, 1, 2, 3](https://zaki-zzz.github.io/LanMend/release-pages.html#en/windows/0123/ab) | none | 0 |
| [0, 1, 3, 6](https://zaki-zzz.github.io/LanMend/release-pages.html#en/windows/0136/ab) | [8192, 16384) and [24576, 28672) | 12,288 |
| [0, 2, 4, 6](https://zaki-zzz.github.io/LanMend/release-pages.html#en/windows/0246/ab) | [0, 28672) | 28,672 |

These are half-open byte ranges. Both input orders gave these ranges on all three targets. A single HTTP request can cover multiple ranges. The server counts file bytes separately from multipart framing.

## What changed from the first experiment

The [earlier test](SHARED-PAGE.md) sampled three placements on synthetic files. Here the targets are the first 4 MiB of the Windows ZIP and both compressed tar archives in [Beta 8](https://github.com/zaki-zzz/LanMend/releases/tag/v0.1.0-beta.8). Their bytes are data only. A holds the target. B has a 64 KiB header followed by the first 1 MiB of the target. On each damaged page we flip one bit at byte offset 17. The eight positions in B have the complementary pattern.

We [fixed the predictions](https://github.com/zaki-zzz/LanMend/commit/2cfaa95f25ec1075173c6cd80efd0182f3b0d56d) before running the grid. The [first attempt](https://github.com/zaki-zzz/LanMend/actions/runs/52892958009) completed only the ZIP. Both gzip prefixes failed during control creation. We followed the [raw-byte option in the manual](https://manpages.debian.org/testing/zsync/zsyncmake.1.en.html), enabled `zsyncmake -Z` for all targets, tested a truncated gzip fixture and reran the entire grid. Only the second run counts below.

## What the receiver requested

Three targets × 70 masks × two orders give 420 paired conditions. Each tool starts with a fresh destination. All three archive jobs ran on Ubuntu 24.04 loopback. zsync 0.6.2-5build1 used two input files and reported `Hash-Lengths: 2,2,4` for both block sizes. The [source-built CLI](https://github.com/zaki-zzz/LanMend/tree/4a84c24515dfc639b8fae1c2d70da898da2ab6f7) ran a preview and an actual recovery at the previewed limit, verifying the target digest. Beta 8 provides sample bytes. Its packaged CLI predates this fine mode.

| Method | Cases fetching file bytes | Total file bytes | Metadata per scan |
|---|---:|---:|---|
| LanMend fine | 0 | 0 | Page map of 1,724, 2,620 or 2,652 bytes |
| zsync 4 KiB | 360 | 3,932,160 | Local control file of 6,355 bytes |
| zsync 1 KiB | 0 | 0 | Local control file of 24,787 bytes |

Page maps and control files serve different roles. The CLI also exchanges a manifest and protocol traffic. These counts cannot establish total network savings or speed. A Windows repeat on the ZIP reproduced all 140 CLI receipts, including credit assigned to each copy. It adds no new damage patterns. Neither host transferred data to another physical computer. See [a shift where zsync needed fewer file bytes](SHARED-PAGE.md#linux-comparisons).

## Why exactly 960 pages?

The [zsync control format](https://github.com/cph6/zsync/blob/master/SPEC.md) describes consecutive block matching. Our prediction for these data was that a 4 KiB page would be downloaded when its intact copy had no intact neighbour. It matched all 420 recorded page multisets. This rule depends on the content. Repeated data elsewhere could also supply matching bytes.

* Page 0 is isolated when the first two owners differ. There are 2 × C(6,3) = 40 such masks.
* At each of pages 1 through 6, both neighbouring owners must differ from the middle. The two orientations give C(5,2) + C(5,3) = 20 masks per page.
* Page 7 always has page 8 intact beside it. That leaves 40 + 6 × 20 = 160 page instances across the 70 masks, or 960 across all targets and orders. The 360 HTTP requests returned 480 ranges.
* At 1 KiB, the damage only affects the first quarter of a page. The donor with that quarter intact also has the next quarter intact.

## Replay

Use Python 3.10+ from the repository root. The first command checks all records and prints one example. Omit `--show` for totals. The second regenerates all 423 source and donor hashes from unmodified Beta 8 downloads in a directory of your choice. The third checks the original Actions artifacts downloaded as linux.zip, windows.zip and macos.zip.

```sh
python -IB checks/release_report.py --show 0136-ba
python -IB checks/release_design.py --archives DIR
python -IB checks/release_report.py --archives ARTIFACTS
```

To remeasure on Ubuntu, use the [workflow](../.github/workflows/release-pages.yml). Install zsync, Go as pinned in go.mod and a C compiler. Build the CLI and run the following for each archive selector, replacing windows with linux or macos for the other two.

```sh
go build -trimpath -buildvcs=false -tags cli -o ./lanmend .
python -IB checks/release_trial.py ./lanmend DIR windows --out windows.json
```

## 中文

[打开交互实测页](https://zaki-zzz.github.io/LanMend/release-pages.html#zh/windows/0246/ab)。先选“连续”，再选“交错”。每份副本都只坏四页，zsync 的 4 KiB 模式从无需补传变成补传 28 KiB。换用 1 KiB 后，文件内容补传量回到零，本地控制文件则从 6,355 增至 24,787 字节。源码版 LanMend 精细模式也无需补传文件内容，每次检查仍需页表、清单和协议通信。

三份目标是 Beta 8 发行压缩包的前 4 MiB。A 存有全部片段，B 只保留前 1 MiB，前面另加 64 KiB 文件头。八页中各坏四页，坏页互补，各在页内偏移 17 处翻转一位。三组均在 Ubuntu 单机回环实测。首轮两个 gzip 片段生成控制文件失败，按手册加上 `-Z` 直接处理压缩字节后全部重测。发行包仅提供样本，精细模式需要从源码构建。

每份目标有 70 种位置和两种副本顺序。420 种条件中，zsync 4 KiB 有 360 种补传，累计 3.75 MiB。补传页的位置与事前预测全部吻合。第 0 页在 40 种排列中孤立，编号 1 至 6 的页各在 20 种排列中孤立，编号 7 后面始终有完好的下一页。合计 (40 + 6 × 20) × 3 × 2 = 960 页。重复内容可能从其他位置提供匹配，不能推广到任意数据。

运行 `python -IB checks/release_report.py --show 0136-ba` 可核对一次请求中返回的两个区间。Windows 上另做的 140 次 CLI 重复测量与 Ubuntu 一致，不增加样本数。文件内容、元数据和总网络开销要分开看。这个实验只比较受控文件恢复，尚未验证双物理机断流。
