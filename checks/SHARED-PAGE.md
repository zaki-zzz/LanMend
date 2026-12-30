# Recover pages without a matching whole chunk in copy B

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
