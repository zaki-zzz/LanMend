# What changes when rsync uses the same block size?

[中文说明](#中文说明) · [Original CLI test](PAGES.md) · [Numerical receipts](refinement-hosted.json) · [Hosted run](https://github.com/zaki-zzz/LanMend/actions/runs/52475147301) · [Tested revision](https://github.com/zaki-zzz/LanMend/tree/7d5a331e7d72a6f5427b3f977ee05228a0cb66ae)

**The file payload ties at 4 KiB.** Smaller rsync blocks move the comparison again. Replacing the default with 1 KiB saves rsync 3,072 file bytes relative to LanMend's page mode. The table excludes map bodies and protocol overhead.

| File content in bytes | Damaged donor | Same donor, blocks 1 and 2 swapped |
|---|---:|---:|
| LanMend ordinary salvage | 101,030,133 | 101,030,133 |
| LanMend page mode | 100,732,929 | 100,732,929 |
| rsync 3.2.7, default | 100,747,585 | 100,782,337 |
| rsync, 4 KiB | 100,732,929 | 100,732,929 |
| rsync, 1 KiB | 100,729,857 | 100,729,857 |

Python 3.10+ can check the archived inputs, reported file totals, page costs and six predictions from a checkout. This command uses the standard library offline.

~~~sh
python -IB checks/refinement.py
~~~

Windows, Linux and macOS ran both LanMend modes on the same regenerated 134,283,265-byte input, once with the original copy, once with the two intact blocks swapped and once with an all-zero copy. Each run used local loopback with fresh profiles, verified the final digest and checked a one-byte-short cap. The all-zero copy saved nothing in either mode. Three operating systems replaying one input test portability. They do not provide three independent samples of real-world damage. A fresh interruption in the same workflow is a separate experiment.

The [Linux control](page_rsync.py) used the same file name under --copy-dest, an empty destination, --no-whole-file and --ignore-times. It checked both file digests and read rsync literal and matched bytes. The earlier default result was known for the fixed donor. The additional options were chosen after seeing that comparison. The observed results are stored even when a model predicts a different count.

## Account for the gap with pencil and paper

Only the first 32 MiB of the donor hold source data. We changed the first byte. The absent suffix accounts for 100,728,833 bytes in every row. Count complete basis blocks that fit inside unchanged runs. Assume there are no extra incidental matches.

The [rsync 3.2.7 block rule](https://github.com/RsyncProject/rsync/blob/v3.2.7/generator.c#L666-L685) gives 11,584 bytes for this file. Losing the first block costs 11,584, and 7,168 bytes remain before the 32 MiB boundary. Together with the suffix this predicts 100,747,585. Swapping two 4 MiB blocks cuts across three additional basis blocks. Add 34,752. Both 4 KiB and 1 KiB divide each 4 MiB run, so their only extra cost is the damaged first block. All six measured counts agree with this particular model.

## Why smaller pages can cost more

The changed FastCDC chunk has 301,300 bytes. Assume the first byte is damaged, each page digest uses 32 bytes and preview and execution each perform one scan. The chunk-specific cost for page length p equals the first page length plus 64 times the number of pages. Other maps, requests, donor transport and network overhead are excluded.

| Hypothetical page | File content | Two extra maps | Combined |
|---|---:|---:|---:|
| 1 KiB | 1,024 | 18,880 | 19,904 |
| 2 KiB | 2,048 | 9,472 | 11,520 |
| **4 KiB, implemented** | **4,096** | **4,736** | **8,832** |
| 8 KiB | 8,192 | 2,368 | 10,560 |
| 16 KiB | 16,384 | 1,216 | 17,600 |

This is a post hoc model of LanMend only. Alternative page sizes were not implemented. Some would also need a wider page mask. Among powers of two from 512 to 65,536 bytes, the implemented size minimizes this cost for this damage pattern. A different position, a different number of scans or multiple damaged pages can change that choice. This calculation does not compare the two protocols' total traffic.

## 中文说明

固定损坏副本上，LanMend 细分模式比默认 rsync 少收 14,656 字节。rsync 改用相同的 4 KiB 粒度后二者正文量一致，改为 1 KiB 后 rsync 又少传 3,072 字节。交换两个完整块后，默认 rsync 另损失三个 11,584 字节的基准块。按完整可复用区间计算，六组预测和实测的残差均为零。

对 LanMend 自身，首字节损坏的片段长 301,300 字节。4 KiB 分页要 74 个摘要，预览和接收共扫描两次，清单额外增加 4,736 字节。加上 4,096 字节正文，共 8,832 字节。若改成 1 KiB 分页，正文虽少，清单却要 18,880 字节。只有 4 KiB 实际运行过，其他粒度仅为事后建模。这里没有比较两种协议的总网络流量。

Windows、Linux 和 macOS 使用相同的合成输入，各自在本机回环测量。下载上限少一字节时须拒绝，恰好够用时须通过，核对成品及原副本的摘要。全零副本保留为无收益对照。实际重做需要编译 CLI，见[步骤](PAGES.md)。
