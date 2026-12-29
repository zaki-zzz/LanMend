# Can two damaged copies complete the same transfer?

[中文](#中文) · [Windows receipt](join-win.json) · [Numerical replay](join_report.py) · [TLS tests](../salvage_join_test.go)

Neither copy is complete. In a 4 MiB test each copy has one changed
byte on each of four pages, all in the same FastCDC chunk. When those
pages do not overlap, the fine CLI can recover the file with **zero file
payload**. It still contacts the sender for a manifest and maps.

## Run the experiment

From a checkout, Python 3.10+ can regenerate the source, derive cut
points and compare all 12 Windows CLI receipts offline.

~~~sh
python -IB checks/join_report.py
~~~

For a live trial, use a Go toolchain as in go.mod and a C compiler.
Build the old peer from [641747c](https://github.com/zaki-zzz/LanMend/tree/641747c5d3c2af4045509b36ec48338f82a2cd7f)
and the new peer from this checkout with `go build -trimpath -tags cli`.
Put the binaries at the paths used below. Pick an unused JSON output.
Use the .exe suffix on Windows.

~~~sh
python -IB checks/join_trial.py ./older ./lanmend --out trial.json
python -IB checks/join_report.py trial.json
go test -tags cli -count=1 -run '^TestJoin' .
~~~

For [your own transfer](PAGES.md#try-it), pass both copies to
`plan-salvage-fine` and to `salvage-fine` after the destination and
the required digest and byte cap for execution. The order determines
which copy gets credit for overlapping pages. Preview again if inputs
change. Keep the copies separate from the checkpoint and output.
This is an opt-in CLI feature.

## File payload in bytes

| Damage within the first FastCDC chunk | Old fine mode | Joined pages | Map per scan, either mode |
|---|---:|---:|---:|
| A lacks pages 0–3, B lacks 4–7 | 16,384 | 0 | 1,180 |
| A lacks pages 0–3, B lacks 3–6 | 16,384 | 4,096 | 1,180 |
| Both lack pages 0–3 | 16,384 | 16,384 | 1,180 |

Both input orders gave the same file byte counts. Each preview and
execution ran in a fresh profile using TLS over Windows loopback.
Execution at the exact cap produced a matching SHA-256 with unchanged
donors. One byte below every positive cap, the CLI refused before
producing output. A zero cap was passed literally. Preview and execution
scan independently. These figures exclude framing, local disk reads,
the cost of getting a donor in place and the separate refusal control.

The prior version could take complete chunks across copies but retained
pages inside a damaged chunk from only one alignment. Now the receiver
first tries the two original neighbouring alignments. If gaps remain,
it checks other copies for the same complete neighbouring chunk at
the same offset. Each eligible alignment can contribute independently
verified pages. Each page has a single owner. Before requesting the
missing part of a block the receiver rechecks the retained ranges. A
change aborts that block. Final chunk, block and file verification
still apply.

There is a bound on the search. Each mixed 4 MiB block gets at most two
page maps. Each chunk considers at most two target offsets across at
most eight copies. When two copies are shifted differently, or no
matching neighbour is available, usable pages can go undiscovered.
The same map budget can require more local reads. No speed, Wi-Fi or
physical two-machine result follows from the table.

## Same input, two other tools

On 29 December 2026 the [hosted trial](https://github.com/zaki-zzz/LanMend/actions/runs/52492167614)
ran the old and new CLI on Linux, Windows and Intel macOS. Each host
reported the same file bytes in both donor orders. That gives 36 CLI
measurements covering **one** synthetic target. Linux also ran six zsync and
eighteen rsync controls. All output digests matched the target.

| Bad pages in common | Old | Joined | zsync 4 KiB | rsync default | rsync 1 KiB | rsync 4 KiB |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 16,384 | 0 | 0 | 8,192 | 4,096 | 16,384 |
| 1 | 16,384 | 4,096 | 4,096 | 8,192 | 4,096 | 16,384 |
| 4 | 16,384 | 16,384 | 16,384 | 8,192 | 4,096 | 16,384 |

All columns count file bytes. LanMend reports received data, zsync
0.6.2-5build1 counts loopback HTTP bodies and rsync 3.2.7 reports
literals. The patterns explain the crossover. Where one donor can
supply every page missing from the other, both multi-input methods
tie at zero. When both lack the same four pages, narrower rsync blocks
isolate the four one-byte changes for a quarter of the file payload.
Both rsync alternate paths were supplied in every run.

For each CLI mode the map cost was 1,180 bytes at preview and again at
execution. A local 6,354-byte control file was supplied to zsync. These
inputs serve different functions. We did not count all traffic.

~~~sh
python -IB checks/donor_comparison.py
~~~

This offline command regenerates the fixture, checks the three canonical
CLI receipt hashes and compares the [archived Linux readings](donor-hosted.json)
with the table, including reversed inputs. It checks recorded results.
To run fresh transfers use the trial commands on this page. If you saved
the original Actions artifacts, place each unchanged ZIP at
`<dir>/{darwin,windows,linux}/origin.zip` and add `--archives <dir>` to
also check each ZIP digest and the exact bytes of all five receipts.

## Closest controls, checked 29 December 2026

[zsync](https://manpages.debian.org/bookworm/zsync/zsync.1.en.html)
already accepts multiple seed files. [Syncthing](https://docs.syncthing.net/users/syncing.html)
can reuse blocks from other files. [desync](https://github.com/folbricht/desync)
uses seed indexes. [rsync](https://download.samba.org/pub/rsync/rsync.1.html)
can select one basis from multiple alternate directories. The comparison
above isolates the receiver change in LanMend. It makes no priority claim.

Linux checks use both copies in both orders. For rsync compare default,
4 KiB and 1 KiB block sizes by literal file bytes. For zsync at 4 KiB
count response bodies served on loopback and record the local control
file size separately. The tests need rsync, zsync and zsyncmake.

~~~sh
python -IB checks/join_rsync.py --out rsync-results.json
python -IB checks/join_zsync.py --out zsync-results.json
~~~

## 中文

两份本地副本各有四页损坏，每页只改一个字节，损坏点在同一个内容分块里。
旧版能跨副本取完整分块，但每个受损分块只能从一个对齐位置取页。
新版先尝试左右邻块给出的对齐，再检查其他副本在相同位置是否有完整匹配的邻块。
核对每页摘要，重合部分只算一次。请求该块缺失数据之前，先重读已选的本地片段。
如果内容变化则停止。最后仍核对分块、整块和成品。

在 Windows 回环的 4 MiB 固定样本上，两份副本损坏位置互补，正文从 16,384
字节降至 0。共同缺 1 页补传 4,096 字节，共同缺 4 页仍需 16,384 字节。
交换副本顺序结果一致。每次扫描清单均为 1,180 字节，预览和执行各扫描一次。
正文为零仍需发送端在线，还要交换清单、文件信息并完成协议握手。

用 `python -IB checks/join_report.py` 离线重算。实际使用时按[细分恢复说明](PAGES.md)
执行预览和接收命令，按相同顺序附上两份副本路径。仅限自选 CLI 模式。
每个混合块最多细分两个分块，每个分块最多按两个位置检查八份副本。
搜索范围以外的完好数据可能无法复用。额外读盘、取回副本、协议流量和
真实双机速度均不在上表范围内。zsync 已有多输入复用，本项实测比较的是
LanMend 新旧版本在同一组数据上的变化。

### 换成 zsync 或 rsync，结果如何？

[云端实测](https://github.com/zaki-zzz/LanMend/actions/runs/52492167614)对同一个
4 MiB 合成目标，在 Linux、Windows、Intel Mac 上分别运行新旧版，交换副本顺序，
共 36 次 CLI 测量。三个系统的补传量一致。[对照表](#same-input-two-other-tools)
另列 Linux 上 6 次 zsync、18 次 rsync 实测。所有成品的摘要都与原件一致。

两份副本的坏页越少重叠，按页合并的收益越大。三组里 zsync 与新版正文补传量
都相同。两份副本恰好坏在同四页时，改用 1 KiB 块的 rsync 只需补 4,096 字节，
新版需要 16,384 字节。每页只有一个字节变化，缩小块长能减少连带重传。

在仓库根目录运行 `python -IB checks/donor_comparison.py` 即可离线核对三平台回执
摘要和两组 Linux 对照。zsync 使用的本地控制文件为 6,354 字节，与 LanMend
每次扫描的 1,180 字节清单用途不同。两者均不能代表整次传输的总流量。
