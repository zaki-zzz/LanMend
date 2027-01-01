# Four pages just beyond the window

[中文](#中文) · [Run the native trial](FINE.md) · [72 Windows receipts](end-win.json)

On one 4 MiB file, copy A lost four pages. Copy B has all four, but every
whole chunk is damaged and a new header shifts the bytes. Make the header
one byte longer than 128 KiB and the [previous CLI](SHARED-PAGE.md) requested
16,384 file bytes. The new CLI recovers those same pages from B.

## Replay

Run `python -IB checks/end_report.py` from a checkout with Python 3.10+.
This offline check reconstructs both copies and the expected page credits
for every pair. Run `python -B reproduce.py` for the repository evidence
gate. To repeat the transfers, build
[6a41b1b](https://github.com/zaki-zzz/LanMend/tree/6a41b1bd664e82590c5d333aaf4cd88d6e23ab2d)
and this revision separately with Go from go.mod, a native C compiler and
CGO enabled. Use a fresh output path for each build and receipt.

```sh
go build -trimpath -buildvcs=false -tags cli -o /path/to/cli .
python -IB checks/bridge_trial.py /path/to/old /path/to/new --out paired.json
python -IB checks/end_report.py paired.json
```

## Results

Windows amd64, Go 1.27.5, TLS loopback. Each row repeats **three** synthetic
files (1, 5 and 6) in both copy orders. The six comparisons in each row agreed.
All figures below count file payload bytes per recovery.

| Header bytes | Additional edit in B | CLI 1 | CLI 2 |
|---:|---|---:|---:|
| 0 | none | 0 | 0 |
| 65,536 | none | 0 | 0 |
| 131,072 | none | 0 | 0 |
| 131,073 | none | 16,384 | 0 |
| 65,536 | one shared damaged page | 4,096 | 4,096 |
| 65,536 | 211 trailing bytes | 0 | 0 |

Six improved, 30 tied. Every recovery succeeded at its exact budget.
Every positive budget failed one byte below it. The output and both input
digests matched. Each preview used 2,936 / 4,468 / 2,688 map bytes for
targets 1 / 5 / 6 respectively. A sender is still required.

The [archived Linux controls](hosted-page.json) use the same inputs and
copy order. Relative to 4 KiB zsync, all 36 payload counts tied. CLI 2 used
fewer file bytes in 36 of 36 against default rsync and in 33 of 36 against
1 KiB rsync, with three ties. These are comparisons to recorded controls.
The CI job also runs fresh Linux controls. Payload excludes control files,
maps, manifests and protocol traffic. Neither throughput nor two-device
performance was measured here.

## How the fallback works

A unique page hit in the old window always takes priority. After a clean
miss, if file sizes differ by more than 128 KiB, subtract the retained
page's distance from EOF in A from the length of B. Try one whole chunk
around that position. Require the same page exactly once at the predicted
offset within the chunk. Check every replacement against the sender's map
and verify the staged bytes and completed file.

An ambiguous window or a read error stops the search for that copy. An
extra byte at the tail can defeat the prediction. The 211-byte case above
is **inside** the window. [Go controls](../salvage_end_test.go) cover a
wrong suffix length outside it, shorter copies, repeated pages and a donor
modified after preview. Per eligible copy and chunk, the read ceiling
stays at one window (266,240 bytes) plus one chunk (up to 1 MiB). A miss
can cost an extra chunk read and file metadata queries.

### Prior work reviewed 2027-01-01 UTC

[rsync](https://rsync.samba.org/tech_report/) and
[zsync](https://zsync.moria.org.uk/paper/ch02.html) locate reusable blocks
with checksums. [desync](https://github.com/folbricht/desync) reuses indexed
seed chunks. [diff-match-patch](https://github.com/google/diff-match-patch/blob/master/python3/diff_match_patch.py)
trims common suffixes. Here suffix **length** supplies a single position to
test using an already verified page. The trailing bytes can differ. The
measured change concerns the fine CLI's existing local read limit.

## 中文

在仓库根目录运行 `python -IB checks/end_report.py` 可离线重建副本、核对
72 份 Windows 回环实测回执。要亲自运行四组传输，见[试跑包](FINE.md)。

A 缺四页，B 有这些页，整块却都坏了。B 多出 131,073 字节的文件头时，
旧版在 128 KiB 窗口内找不到定位页。新版按这页距离 A 文件尾的字节数，
从 B 末尾回推位置。仅当窗口没有匹配、两份副本长度差超过搜索半径、
候选块完整且定位页唯一吻合时，才逐页验算。尾部多一个字节就可能推错。
每个候选最多读一个窗口和一个块。旧版直接跳过的情况可能多读一个块。

三份合成文件、六种条件、两种输入顺序共 36 组。6 组正文补传从 16,384
字节降到 0，30 组持平。双方都损坏同一页时仍补传 4,096 字节，限额
4,095 字节会被拒绝。三个样本每次预览分别传输 2,936、4,468、2,688
字节映射表。两份输入保持原样，输出摘要全部吻合。

与同样本 Linux 归档对照相比，正文补传量与 4 KiB zsync 36 组持平，
比默认 rsync 少传 36 组，比 1 KiB rsync 少传 33 组、持平 3 组。
仅比较正文，未测总流量、传输速度和物理双机表现。桌面版保持原样。
