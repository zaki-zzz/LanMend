# What if one damaged copy has an extra header?

[中文](#中文) · [Windows receipts](offset-win.json) · [Replay](offset_report.py) · [Go tests](../salvage_offset_test.go)

Copy A has four damaged pages. B can supply all four but starts with 37 extra
bytes. The [previous CLI](https://github.com/zaki-zzz/LanMend/blob/eaa19669c796288e4b64eaa814f3523f70e5a033/checks/JOIN.md)
still asked the sender for 16,384 file bytes. The new fine mode finishes
with zero file bytes and the same map size. It still needs the sender.

## Reproduce in a checkout

With Python 3.10 or later, run `python -IB checks/offset_report.py`.
The replay regenerates a 4 MiB target and its two donors, reconstructs
chunk boundaries and page ownership, and checks all 24 CLI receipts.
For the full repository comparison run `python reproduce.py`. Both
use stored measurements and run offline.

| Extra bytes on B | Bad pages in common | Parent file bytes | New file bytes |
|---:|---:|---:|---:|
| 37 | 0 | 16,384 | 0 |
| 37 | 1 | 16,384 | 4,096 |
| 37 | 4 | 16,384 | 16,384 |
| 0 | 0 | 0 | 0 |
| 0 | 1 | 4,096 | 4,096 |
| 0 | 4 | 16,384 | 16,384 |

Each row holds for both input orders. This Windows loopback trial used one
synthetic target. Each preview and each execution used 1,180 bytes of maps
(15 chunk records and 20 page digests). The transfer also needs the manifest
and TLS framing. Each completed file matched the target digest. At every
positive limit the CLI refused a cap one byte smaller. Input digests stayed
unchanged. Nothing here measures network speed or the cost of obtaining B.

## Why 37 bytes mattered

The first intact neighbour starts at byte 80,591 in A and 80,628 in B.
The old index kept one position per matching chunk. A shared offset worked
for equally aligned copies. Now a fine-mode scan of multiple copies also
records the first match in another file when its position differs. An
intact neighbour suggests a starting position in that file. Each page must
still match its digest before it can replace bytes from the sender.

Input order can change credit without changing the total. With B first,
its last chunk crosses the 4 MiB boundary. A supplies the final 108,783
bytes plus four pages in the complementary case. With A first, B supplies
just those four pages. No byte counts twice.

The lookup retains at most one indexed position per key and file. Two
neighbours can suggest up to four positions per copy including the original
probes. The two-map limit per mixed block stays in force. The extra index
and reads cost local resources. A repeated chunk, missing neighbour or
an edit inside the gap can still prevent reuse.

## Live trial

Build both CLIs with the Go version in go.mod and a C compiler. Build
the control from `eaa19669c796288e4b64eaa814f3523f70e5a033` in a
separate checkout. Use a new JSON output name and add .exe on Windows.

~~~sh
go build -trimpath -tags cli -o lanmend .
python -IB checks/join_trial.py --offsets ../control/lanmend ./lanmend --out trial.json
python -IB checks/offset_report.py trial.json
go test -tags cli -count=1 -run '^TestOffset' .
~~~

The [exact input recipe](../SPEC.md)
was recorded after observing the parent's 37-byte case. The aligned
fixture comes from the [previous two-copy trial](JOIN.md).
Prior work reviewed on 30 December 2026 UTC includes
[zsync's multiple input files](https://manpages.debian.org/bookworm/zsync/zsync.1.en.html),
[desync seed indexes](https://github.com/folbricht/desync) and
[content-defined matching in cdc_rsync](https://github.com/google/cdc-file-transfer/blob/main/README.md).
The comparison above isolates LanMend's neighbour lookup. The
[hosted workflow](../.github/workflows/orphan.yml) also tests both donor
orders on Linux with zsync and rsync. Its CLI file bytes, HTTP body bytes,
control size and rsync literals are separate counters.

## 中文

给副本 B 加 37 个字节的文件头，A 和 B 的第一个完好相邻块便分别从
80,591 和 80,628 字节处开始。旧版只保留一个位置。新版在多副本精细恢复时，
按文件记录首个不同位置，核对完好相邻块，再把偏移差用于定位受损块内的页。
每页验证成功后才能计入本地复用量。已找到的页只记一次。

在 Windows 回环实测中，A 和 B 各坏四页。若损坏位置完全错开，
带前缀时的正文补传量从 16,384 字节降到 0。共同缺一页时从 16,384
降至 4,096 字节，四页都缺时仍要传 16,384 字节。无前缀的三组对照
保持原结果。交换副本顺序不改变补传量，但会改变归属。B 在前时，最后
108,783 字节跨过分块边界，由 A 提供。

在仓库目录用 Python 3.10 及以上版本运行 `python -IB checks/offset_report.py`，
即可重建输入并检查 24 份回执。所有成品与源文件摘要相符。只要补传量大于零，
把预算减少一字节就会拒绝。预览与实际执行各有 1,180 字节映射量，另有
清单和协议开销。实验只使用一个合成目标，未测真实双机速度。

此改动增加本地索引和读盘开销，沿用每块最多两张细分映射。
若相邻块也坏了、同一块在副本内多次出现或中间又有插入，仍可能漏掉可用页。
