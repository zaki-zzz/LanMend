# Recover pages without a matching whole chunk in copy B

This report compares d607000 with the window-only algorithm in
[fine-cli-1](https://github.com/zaki-zzz/LanMend/tree/6a41b1bd664e82590c5d333aaf4cd88d6e23ab2d).
For the next comparison see [recovery from the end of the file](END.md).
本文保留首版窗口算法的原始对照。新版见[从文件尾找回四页](END.md#中文)。

[中文](#中文) · [Windows receipts](bridge-win.json) · [Protocol](../SPEC.md)

A has four damaged pages. B still has the bytes, but an extra header moves
them and every complete target chunk in B has changed. Can A tell us where
to read in B? With a 64 KiB header on target 1, A first, the fine CLI under
[d607000](https://github.com/zaki-zzz/LanMend/blob/d607000bfe9f59e77fee968843ed5a7a01c6bd36/checks/ANCHORS.md)
fetched 16,384 file bytes. This source build fetched zero. Each scan still
used 2,936 map bytes plus the manifest and protocol traffic.

## Replay

From the repository root with Python 3.10+ and its standard library, run
`python -IB checks/bridge_report.py`. It rebuilds the fixtures, checks that
no whole target chunk occurs in B and verifies 72 recorded receipts
against expected page matches. To measure again, build both revisions
with `go build -trimpath -buildvcs=false -tags cli -o <path> .` using
different output paths. Run the commands below with a fresh output path.

```sh
python -IB checks/bridge_trial.py /path/to/old /path/to/new --out bridge.json
python -IB checks/bridge_report.py bridge.json
```

## Windows loopback

Each row uses three 4 MiB synthetic files and both orders of the two
copies. Target 1 is the original regression. Targets 5 and 6 are additional
files fixed before comparison. Each entry is file bytes per recovery.
All six comparisons on each row gave the same result.

| Header on B (bytes) | Extra edit in B | Pairs | d607000 | This build |
|---:|---|---:|---:|---:|
| 0 | none | 6 | 16,384 | 0 |
| 65,536 | none | 6 | 16,384 | 0 |
| 131,072 | none | 6 | 16,384 | 0 |
| 131,073 | none | 6 | 16,384 | 16,384 |
| 65,536 | page 3 also damaged in B | 6 | 16,384 | 4,096 |
| 65,536 | 211 bytes appended | 6 | 16,384 | 0 |

The map stayed at 2,936 / 4,468 / 2,688 bytes per scan for targets 1 / 5 / 6.
Both builds checked the same input and output digests. Each recovery
succeeded at the exact file budget. Positive cases were also refused one
byte below it. These paired scenarios tell us about file bytes on three
synthetic files. They do not estimate field frequency, network costs or speed.

## How the receiver finds B

After the normal neighbour checks, take one verified 4 KiB page near the
middle of the partially recovered chunk. Use its position in A to search
within ±128 KiB in B. Skip ambiguous matches, including overlapping ones.
A unique match gives an offset. Verify each new page against its digest
in the existing map. Check bytes again during staging and verify the
completed chunk and file. Without a shared full page the receiver can
still need all four pages. See [the TLS controls](../salvage_join_test.go).

The extra work per eligible copy and refined chunk is one local window
read of at most 266,240 bytes and, on a unique match, up to one chunk
(1 MiB). The existing two-refinement limit and wire format stay unchanged.
Only the opt-in fine CLI uses this search. The desktop and Beta 8 download
do not include this change.

Compared on 2026-12-30 UTC, [zsync](https://zsync.moria.org.uk/paper/ch02.html)
scans local data with block checksums and [desync](https://github.com/folbricht/desync)
can index multiple seeds. This test asks if a page already verified from
another copy can replace a missing whole-chunk reference in LanMend
without sending more map bytes.

## Same inputs on three hosted systems

[Run 52855395109](https://github.com/zaki-zzz/LanMend/actions/runs/52855395109)
tested [5f45449](https://github.com/zaki-zzz/LanMend/commit/5f45449033bd66698a8a0ee31dd0e1a51c3939bd)
against d607000 on Windows, Ubuntu and Intel macOS. Each host reproduced
the 72 CLI receipts above. These are repeated measurements of the same
three files. Each transfer stayed on its own host.

### Linux comparisons

For each row, compare the new CLI with one tool setting across all 36
conditions. Fewer, tied and more describe LanMend's file bytes.

| Other tool | Fewer | Tied | More |
|---|---:|---:|---:|
| zsync 0.6.2-5build1, 4 KiB | 0 | 30 | 6 |
| rsync 3.2.7, default | 33 | 0 | 3 |
| rsync, 1 KiB | 30 | 3 | 3 |
| rsync, 4 KiB | 33 | 3 | 0 |

At a 131,073-byte shift, zsync still recovered the missing pages from
the two inputs. LanMend fetched 16,384 bytes in both orders. Even rsync's
result depended on the order. On target 1 at that shift the default used
8,192 literal bytes with A first and 36,759 with B first.

The Linux runs use two `-i` files for zsync and two `--copy-dest` directories
with `--no-whole-file --ignore-times` for rsync. They count HTTP body bytes
and literal data respectively. The zsync control file was 6,355 bytes per
trial, supplied locally. It serves a different purpose from a LanMend map.
Do not use this table to compare total network traffic.

Run `python -IB checks/shared_page_archive.py --rows` for the table and
all individual rows. Add `--archives DIR` to check the original GitHub
artifacts saved as Linux.zip, macOS.zip and Windows.zip. The offline check
regenerates CLI receipts, checks the controls and verifies receipt digests.
To remeasure Linux controls with both tools installed, run
`python -IB checks/bridge_controls.py bridge.json --out bridge-linux.json`
after collecting the two-build measurements above.

## Does it matter which four pages are damaged?

[Try the recorded cases](https://zaki-zzz.github.io/LanMend/page-gap.html#en/single/1/ab)
· [Linux job](https://github.com/zaki-zzz/LanMend/actions/runs/52857295037)
· [Raw observations](page-placement.json)

The six losses to zsync prompted a second question. Keep B's 65,536-byte
header and the edits in its later chunks fixed. Within the first eight
pages, damage four pages in A and the other four in B. Move the damage
without changing its amount. Measure zsync twice, once per block size.

| Damaged pages in A | LanMend file bytes | zsync 4 KiB body | zsync 1 KiB body |
|---|---:|---:|---:|
| 0, 1, 2, 3 | 0 | 0 | 0 |
| 0, 1, 4, 5 | 0 | 0 | 0 |
| 0, 2, 4, 6 | 0 | 28,672 | 0 |

Each cell is the per-run result for every one of the three targets and
both orders. The first row repeats six earlier conditions. These 18
comparisons reuse known files. No independent holdout was added.

With alternating damage, using 1 KiB blocks brought the zsync body down
to zero and increased its local control from 6,355 to 24,787 bytes.
Both controls reported `Hash-Lengths: 2,2,4`. The observed dependence on
placement motivates further tests on real partial files. No cause inside
zsync was isolated. Local I/O, control bytes and file payload are different
quantities. A zero entry still involves metadata and communication.

With Python 3.10+, run `python -IB checks/page_gap.py` to reconstruct each
view, compare the repeated rows and verify the archived placement receipt.
The optional `--archive placement-linux.zip` also checks the original archive.
[The source revision](https://github.com/zaki-zzz/LanMend/commit/fa76acdbc84b03cf511d37a530495d3e12a17e77)
records the placement protocol. On Ubuntu 24.04 with Go and zsync installed,
repeat from the repository root with a fresh output file.

```sh
go build -trimpath -tags cli -o ./lanmend .
python -IB checks/placement_trial.py ./lanmend --out placement.json
python -IB checks/placement_report.py placement.json
```

## 中文

副本 A 前四页有损坏。副本 B 里有需要的字节，但多了一段文件头，而且
每个目标分块都至少坏了一个字节。旧版找不到完整邻块来定位。新版在常规
查找后，从 A 已核实的内容里选一页 4 KiB，在 B 对应位置前后各查找
128 KiB。只接受唯一匹配，用它确定偏移，再分别核验各页、暂存内容、完整块
和最终文件。没有共同完整页或位置不唯一时，仍可能要补传全部缺页。

上表每行覆盖三份 4 MiB 合成文件和两种副本顺序。Windows 回环实测中，
24 组正文从 16,384 字节降至 0，6 组共同损坏一页时降至 4,096 字节。
文件头超出窗口 1 字节，余下 6 组仍须补传 16,384 字节。每次扫描的映射
分别为 2,936、4,468、2,688 字节，清单与协议通信另计。每个符合条件的
副本每次细化最多额外读取 266,240 字节，唯一命中后再读至多 1 MiB。
对照只衡量正文量，未测跨物理机速度和实际用户发生率。

在仓库根目录运行 `python -IB checks/bridge_report.py` 可离线核对 72 份回执。
用上面的两条命令可从两个源码版本重新实测。新功能仅在源码构建的命令行
精细模式生效，桌面端和 Beta 8 下载包保持原样。

### 三系统复核与 Linux 同文件对照

[三系统实测](https://github.com/zaki-zzz/LanMend/actions/runs/52855395109)中，
Windows、Ubuntu 和 Intel 版 macOS 各复现了相同的 72 份命令行回执。
三套系统都在各自机器内传输，使用同样的三份文件。

按 36 组正文量比较，LanMend 对默认 rsync 少传 33 组、多传 3 组。
将 rsync 块长改为 1 KiB，结果为 30 组少传、3 组持平、3 组多传。
面对 4 KiB 的 zsync，LanMend 有 30 组持平、6 组多传。多传的六组
全部处于窗口外 1 字节。zsync 仍能找到这些页面。其本地控制文件为
6,355 字节，与 LanMend 映射的用途不同。

运行 `python -IB checks/shared_page_archive.py --rows` 可查看全部条件、
副本顺序以及 4 KiB 的 rsync 对照。

### 同样坏四页，换个位置会怎样？

[打开中文实测演示](https://zaki-zzz.github.io/LanMend/page-gap.html#zh/single/1/ab)
· [Linux 原始记录](page-placement.json)

先固定副本 B 的文件头为 65,536 字节和后续分块的改动。在前八页里，
让 A 损坏四页，B 损坏另外四页。每页只改一个字节。将 A 的坏页从
连续四页改成两对，再改成隔一页坏一页。每种分布仍用原来的三份文件，
交换两份副本的输入顺序。首组的六个条件与前一轮重复。

连续四页和两对坏页时，三种设置都能在本地拼齐正文。坏页交错时，
六次测量中 LanMend 每次补传 0 字节，4 KiB 块的 zsync 每次补传
28,672 字节。改用 1 KiB 块，zsync 正文量也降至 0，本地控制文件
从 6,355 增至 24,787 字节。这组对照只能说明具体文件和设置下的差异。

运行 `python -IB checks/page_gap.py` 可核对原始回执、六组重复条件和
页面全部 36 种视图。真实重测命令见上方英文说明。
