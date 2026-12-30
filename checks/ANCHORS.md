# When two copies no longer share the same neighbour

[中文](#中文) · [Windows measurements](anchor-win.json) · [Replay](anchor_report.py) · [TLS tests](../salvage_offset_test.go)

Give one damaged copy a 64 KiB header. Its bytes can be correct at
the position of a whole target chunk, yet the local chunker may have
cut those bytes into different pieces. Looking for that exact chunk
can miss reusable pages.

## Reproduce

From the checkout with Python 3.10 or newer, run:

~~~sh
python -IB checks/anchor_report.py
~~~

This rebuilds the synthetic files in memory, derives the cuts, predicts
which pages each file can supply, and compares the results with 192 CLI
receipts from Windows loopback. It does not start another transfer.
Use `python reproduce.py` to include the other repository checks.

## What changed

In target 1, the first chunk ends at byte 308,135. For the second
copy with a 65,536-byte header, the chunker splits the second and third
target chunks differently. The first complete match in its index is
chunk four, starting at target offset 1,026,831. Subtracting the lengths
back to the start gives the missing run's position in that copy.
The receiver checks the matched chunk at its local offset, verifies
every retained page and checks the final output digest.

[The previous version](https://github.com/zaki-zzz/LanMend/blob/094ba8a93183cdb30ff200a5d7708e6f6ec4210d/checks/OFFSETS.md)
tried the closest neighbour's key in all copies. The receiver now walks
the known chunks on each side once, choosing a reference separately for
each copy. Existing probes retain priority. Each copy still gets at most
two shared and two additional positions per missing chunk. This spends
more local index lookups, with at most two page maps per mixed block.

## Paired measurements

| Target | Role | Lower payload | Equal | Higher | Map bytes per scan, both builds |
|---|---|---:|---:|---:|---:|
| 1 | Development | 8 | 16 | 0 | 2,936 |
| 2 | Development | 0 | 24 | 0 | 3,220 |
| 3 | Additional check | 4 | 20 | 0 | 2,720 |
| 4 | Additional check | 8 | 16 | 0 | 3,424 |

Each row reuses one 4 MiB target. Twelve header lengths including zero
and two input orders give 24 paired conditions. The first two targets
informed the change. Targets 3 and 4 were specified before their first
trial. All reductions were from 16,384 file bytes to zero. In the other
conditions the previous version already needed zero file bytes. A live
sender still supplies the manifest and maps. Headers, TLS, local reads
and the cost of obtaining copies are outside these counts.

**Historical limit at d607000.** [A later test](SHARED-PAGE.md) recovers
these pages under a bounded shift. In the original `TestOffsetNoIntactAnchorTLS`, B has every
page missing from A. Changing one byte in every other target chunk in B
removes the complete references. The receiver then fetches all four
pages (16,384 bytes). This separate negative control is outside the table.
The method can also miss pages if edits change alignment between the
reference and the gap.

## Live measurements

Build the old CLI at commit `094ba8a93183cdb30ff200a5d7708e6f6ec4210d`
and the current CLI in separate directories using the Go version in
go.mod and a C compiler. Use a fresh output path and add .exe on Windows.

~~~sh
go build -trimpath -buildvcs=false -tags cli -o lanmend .
python -IB checks/anchor_trial.py ../previous/lanmend ./lanmend --out fresh.json
python -IB checks/anchor_report.py fresh.json
go test -tags cli -run '^TestOffset' -count=1 .
~~~

Each row stores received bytes, credit for the first and second input,
map bytes, the rejected cap (null for zero payload) and the output
SHA-256. The two rows in each order refer to the previous and current
build respectively. Each execution follows a fresh preview and uses the
exact cap. The harness also checks inputs before and after and tests a
one-byte-smaller cap when applicable.

## Earlier 37-byte header trial on three hosts

Run `python -IB checks/offset_archive.py` for the separate
[hosted comparison](https://github.com/zaki-zzz/LanMend/actions/runs/52830954130)
at 094ba8a. This verifies 24 CLI receipts per host against regenerated
JSON and the saved hashes. Linux, Windows and Intel macOS all produced
the same file bytes. The [archive](offset-hosted.json) also records
each GitHub artifact ID and ZIP SHA-256. To check the downloaded ZIPs
directly, put them in one directory as Linux.zip, Windows.zip and
macOS.zip and pass `--archives DIRECTORY`.

| Common bad pages | Fine CLI | zsync | rsync 1 KiB A,B | rsync 1 KiB B,A |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 4,096 | 5,083 |
| 1 | 4,096 | 4,096 | 4,096 | 5,083 |
| 4 | 16,384 | 16,384 | 4,096 | 4,059 |

The columns count file bytes for the CLI, loopback HTTP response bodies
for [zsync](https://manpages.debian.org/bookworm/zsync/zsync.1.en.html)
and literals for [rsync](https://download.samba.org/pub/rsync/rsync.1).
The Linux controls used the same donor files in both orders. The first
two tools tied for all six shifted inputs. With four shared bad pages,
smaller rsync blocks isolated the edits more closely. Each CLI preview
and execution scanned 1,180 map bytes. zsync received a local 6,354-byte
control file. Neither column counts total traffic. These tool comparisons
belong to the earlier target only.

## 中文

一份副本多了文件头，即使相同字节仍在，内容分块的边界也可能变化。
第一份目标文件的 64 KiB 前缀实验中，第二、三块都无法在 B 的索引中
直接找到，第四块才重新对齐。现在从缺口向两侧查找，每份副本各自选择
最近能找到的完整块。复核该块，再逐页校验。每份副本每侧仍只增加一个
候选位置，每个混合块最多两张细分映射。

在 Windows 回环测试中，4 份 4 MiB 合成目标文件各测 12 种前缀长度和
两种副本顺序。前两份用于排错，48 组中 8 组减少补传。后两份在测试前
固定，48 组中 12 组减少补传。所有改善均从 16,384 字节降至 0，其余
条件原已为 0。这里的零只指正文，仍然需要清单、映射和协议通信。
在 d607000 版本中，单独破坏 B 的完整邻块后，旧接收端仍须补传
16,384 字节。[新实验](SHARED-PAGE.md#中文)给出了可恢复的范围。运行 `python -IB checks/anchor_report.py` 核对 192 份回执。

三系统表格是早先的 37 字节前缀实验。Linux 的六组输入下，zsync 与
当时的 LanMend 正文量持平。两份副本共同缺四页时，rsync 使用 1 KiB
块只需传 4,059 或 4,096 字节。运行 `python -IB checks/offset_archive.py`
复算。不能据此推断两台物理机之间的传输速度。
