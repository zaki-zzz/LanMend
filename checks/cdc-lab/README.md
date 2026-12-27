# What survives a one-byte edit? · 改一个字节还剩多少可用数据？

This offline lab reconstructs each output in a temporary directory and checks its SHA-256. The first four columns estimate missing file **bytes** by copying misses from the source. The last column uses rsync's literal-data statistic. These historical lab runs used no transfer protocol. See [multi-source recovery](../SALVAGE.md) for real transfers in newer builds.

实验在临时目录实际重建成品并核对 SHA-256。前四列为模型从源文件读取的缺失内容字节数，最后一列是 rsync 进程报告的新传字节。此处仅记录原离线实验。新版实传另见[多来源抢救](../SALVAGE.md)。

| Case / 场景 | Fixed 4 MiB | FastCDC | Union / 并集 | +4 KiB | rsync |
|---|---:|---:|---:|---:|---:|
| 16 MiB, insert one byte at start / 首部插入 | 16,777,217 | 371,463 | 371,463 | 371,463 | 1 |
| Repeated half, edit last / 重复半份改末尾 | 8,388,608 | 1,048,576 | 1,048,576 | 4,096 | 688 |
| Seeded half, edit last / 低重复半份改末尾 | 8,388,608 | 8,537,742 | 8,388,608 | 8,388,608 | 8,390,400 |
| Unchanged / 完整副本 | 0 | 0 | 0 | 0 | 0 |
| Corrupt one basis byte / 副本单字节损坏 | 4,194,304 | 419,804 | 270,670 | 4,096 | 4,096 |
| 256 MiB demo, first / 原演示改首 | 138,412,032 | 134,217,728 | 134,217,728 | 524,288 | 787,136 |
| 256 MiB demo, last / 原演示改末 | 134,217,728 | 134,217,728 | 134,217,728 | 528,384 | 775,552 |
| 256 MiB seeded, first / 原低重复改首 | 138,412,032 | 134,514,007 | 134,497,139 | 134,221,824 | 134,234,816 |
| 256 MiB seeded, last / 原低重复改末 | 134,217,728 | 134,234,596 | 134,217,728 | 134,217,728 | 134,223,232 |

## Design · 方法

- Same-offset 4 MiB blocks model checkpoint reuse. FastCDC uses 64/256/1024 KiB minimum, target and maximum with normalization 2. Match length and SHA-256 at any indexed chunk offset. Clip overlaps while advancing the source offset by the same amount. Count each byte once.
- The fourth arm was added **after** seeing the repetitive failure. It also indexes 4 KiB aligned blocks. A 128 MiB basis contains 32,768 blocks. A naive full list of SHA-256 digests costs 1 MiB before offsets and framing. Only 129 digests are distinct in the demo, versus all 32,768 in the seeded basis. This could reverse a small payload advantage. CPU, memory and actual wire bytes need separate measurements.
- 固定块仅核对相同偏移。内容分块在索引内按长度和摘要跨偏移查找。重叠处裁剪时同步前移副本读取位置，避免重复计数。第四组为发现重复样本失败后的追加探索。若全量交换细粒度摘要，光摘要就需 1 MiB，可能抵消节省的内容字节。原演示只有 129 个不同摘要，低重复样本有 32,768 个。仍需测量元数据、内存及真实网络成本。

## Replication · 复测

In this directory with Go 1.27.5 and Python 3.10+, use fresh output filenames. No external packages are fetched. Local rsync is optional for the small cases. Run `python reproduce.py` from the repository root for the standard-library receipt comparison.

在本目录运行下列命令，使用未占用的输出文件名。小样本可选本地 rsync。只复核已归档数据时，在仓库根目录执行 `python reproduce.py`。

```sh
go test ./...
go run . -out local.json
python basis.py local-basis.json
```

The 16 MiB fixtures use Go math/rand seed 1019. The repetitive case repeats 16 KiB. Half means the first 8 MiB. The inserted byte is 0xa5. The corruption case flips the middle byte only in the copy. [Original Ubuntu receipts](linux-original.json) from an independent Devin run use rsync 3.2.7 with --no-whole-file --ignore-times --stats. [Windows receipts](windows.json) reproduce the fixed and FastCDC counts, and add the two unions. Skip the unavailable Windows rsync rows. For [the 256 MiB rerun](basis-windows.json), basis.py regenerates [the original fixtures](../BASIS.md), checks source identity and uses the saved half. The rsync column for these large cases comes from the archived --partial-dir results. The lab does not invoke rsync on Windows for that table.

16 MiB 样本使用 Go 固定种子，重复内容周期 16 KiB。首部插入一个字节，损坏对照只翻转副本中间一位。独立 Ubuntu 实验由 Devin 执行，Windows 复测两种原始算法并加入两种并集。大样本按原脚本重建并验证源文件摘要，rsync 对照来自原始回执。所有计时均为单次记录。

## Prior work · 相关工作

Reviewed 2026-12-27. [FastCDC](https://www.usenix.org/conference/atc16/technical-sessions/presentation/xia), [desync](https://github.com/folbricht/desync) and [rsync](https://rsync.samba.org/tech_report/) already provide content-defined chunking or reuse across offsets. We compare recovery models on the same inputs. The included [Go source](https://github.com/jotfs/fastcdc-go/tree/v0.2.0) is version 0.2.0 under its [Apache 2.0 license](third_party/fastcdc/LICENSE). The comparison makes no claim to invent these methods.

已有工作覆盖内容分块和跨位置匹配。本实验在相同输入下对比恢复策略，保留第三方实现的许可和来源。
