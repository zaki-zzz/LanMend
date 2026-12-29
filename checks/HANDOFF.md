# Recover a stopped transfer after losing the task database

[中文说明](#丢失任务数据库后如何抢救临时文件) · [Receipts](orphan-hosted.json) · [Workflow](https://github.com/zaki-zzz/LanMend/actions/runs/52441972170) · [Tested revision](https://github.com/zaki-zzz/LanMend/tree/6c22113b8afb29f9f625964635eaba8445eba404)

**Linux, Windows and macOS each recovered 33,253,132 bytes from one damaged copy.** The sender still had the complete file. The receiver had no task history or original path. Each host verified the same output SHA-256 after fetching 101,030,133 bytes of file content.

## If this happens to you

1. If the old task database and working file are intact, follow [Compact receive](COMPACT.md) on the original machine. That uses less scratch space.
2. If the database is gone, make sure the old receiver has stopped. Leave its private `.lanmend-…` file untouched. Make a **separate regular copy** in a folder you control. The copy can contain private data. Keep it off public issue trackers.
3. Ask a trusted sender to offer the exact original again. Start an ordinary [recovery with a local copy](SALVAGE.md) into a new path. Add only the separate copy under **Local copies**. Keep the donor outside the destination's checkpoint directory. Allow space for ordinary assembly and for the copy.
4. Check the digest and remaining file bytes in the preview. If the quote is useful, confirm. Verify the final SHA-256 against the sender's original. Skipped requests may reveal matches to the sender.

This helps when the copy is **already accessible**. Shipping the whole donor over the same constrained link can cost more than starting over.

## Reproduce from the repository root

Python 3.10+ and the standard library suffice to rebuild the synthetic input, check the stored measurements and print the table. No download or executable is needed after checkout.

~~~sh
python -I -B checks/handoff_report.py
~~~

For a live test, use a local CLI built from this revision, the Go toolchain in `go.mod`, a C compiler and 2 GiB of temporary space. On Windows use `./lanmend.exe` in both commands.

~~~sh
go build -trimpath -tags cli -o ./lanmend .
python -I -B checks/orphan_trial.py ./lanmend
~~~

This regenerates the [fixed donor](orphan-reference.json) in a temporary directory, runs the three controls and the reordered case over loopback, then cleans up. To capture a new interruption and hand it to separate OS jobs, see [the exact steps](../.github/workflows/orphan.yml).

## Results in bytes

| Input available to the receiver / 接收端已有数据 | LanMend received / 新收 | Reused / 复用 | Map per scan / 每次扫描清单 | Linux rsync literals / 新传 |
|---|---:|---:|---:|---:|
| Empty profile / 全量对照 | 134,283,265 | 0 | 0 | — |
| All-zero copy / 全零副本 | 134,283,265 | 0 | 16,704 | — |
| Linux interruption / Linux 新强退 | 101,030,133 | 33,253,132 | 13,140 | 100,747,585 |
| Fixed donor / 固定副本 | 101,030,133 | 33,253,132 | 13,140 | 100,747,585 |
| Fixed donor, blocks 1 and 2 swapped / 固定副本对调两块 | 101,030,133 | 33,253,132 | 13,140 | — |

**Why these numbers?** The source has 32 blocks of 4 MiB plus 65,537 bytes. The stopped Linux receiver had written eight blocks. We flipped the high bit of byte zero in a copy. Seven whole blocks contributed 29,360,128 bytes. Of the damaged block, only the first 301,300-byte chunk needed retransmission. The rest contributed 3,893,004 bytes. Preview and actual receipt agreed. The receiver refused a 101,030,132-byte cap and succeeded with one more byte.

Two independent stops produced the **same donor digest**. The fixed run checks repeatability on that input. Neither the copies nor the operating systems count as independent input samples. A [separate Windows stop](orphan-win.json) had eight registered blocks and nine complete blocks on disk. Reusing the extra write brought the total to 37,447,436 bytes. Read the inventory before comparing outcomes.

An aligned comparison alone would miss both moved blocks, or 8,388,608 bytes. The live receiver found both. The Python check reconstructs these particular byte ranges and validates receipts. It cannot certify the planner's choice for arbitrary duplicates or shifted data.

**Control that did better.** [rsync 3.2.7](https://download.samba.org/pub/rsync/rsync.1) needed 282,548 fewer literal bytes in the same-donor comparison. We used matching basenames, `--copy-dest`, `--no-whole-file`, `--ignore-times` and `--stats`. [desync](https://github.com/folbricht/desync) also supports seeds. Prior work reviewed 2026-12-29. No priority claim.

The donor occupies 134,283,265 logical bytes. Job artifacts carried that synthetic file between runners. All actual transfers ran over local loopback. File payload excludes donor transport, manifests, maps, TLS, TCP and retries. Each preview and execution scans separately. These trials cannot measure Wi-Fi failure, throughput, real-user adoption or total traffic. The [first macOS job](https://github.com/zaki-zzz/LanMend/actions/runs/52441090143/job/162224519616) exited after recovery because its Bash wrapper expanded an empty array. The table uses the successful rerun for all three systems. The first Linux result supplies the fixed reference.

## 丢失任务数据库后如何抢救临时文件

**前提是发送端仍有完整原件，接收端能直接读取残留副本。** 如果账本仍在，优先在原设备使用[单文件续传](COMPACT.md)，所需空间更少。

1. 确认原接收进程已停止。保留原来的 `.lanmend-…` 临时文件，另拷一份普通文件到自己控制的目录。临时文件可能包含私人内容，请勿上传到公开工单。
2. 请可信发送端重新分享同一份原件。选择新目标，在普通模式的[本地副本](SALVAGE.md)里加入刚才的拷贝。副本放在断点目录之外，为副本、普通断点和最终成品预留空间。
3. 核对摘要、待传文件字节数，确认后接收。完成后与发送端原件核对 SHA-256。跳过哪些块会让发送端推测本地已有内容。

在仓库根目录执行 `python -I -B checks/handoff_report.py` 即可离线复算上表。需要 Python 3.10 以上。实机复测命令见上方，需 Go、C 编译器与 2 GiB 临时空间。Windows 将两条命令中的程序名换成 `./lanmend.exe`。

**核算过程。** Linux 强退时写完 8 块，每块 4 MiB。副本首字节翻转一位后，7 块完整复用，另从受损块找回 3,893,004 字节。合计复用 **33,253,132 字节**。三系统均在限额 101,030,132 字节时拒绝，增加一字节后完成。把编号 1 和 2 的块对调后，按原位置比较会少计 8 MiB，实测仍全部找回。全零副本没有节省文件内容，还需要分块清单。

**对照与范围。** 同一副本下 rsync 少传 282,548 字节。两次 Linux 强退所得副本摘要相同，三种系统、固定重放和新强退不能算作多个独立样本。另一次 Windows 强退登记了 8 块，盘上有 9 个完整块，所以多复用 4 MiB。首次 macOS 已完成接收，但脚本展开空数组报错，修复后整组重测通过。

副本逻辑长度为 134,283,265 字节。若还要沿同一受限链路搬运它，可能比重传整份文件更贵。实验用作业附件交接合成副本，各系统均在本机回环收发。表中清单按每次扫描计算，预览和接收各算一次。文件载荷不含搬运副本、清单、协议与重试。尚未据此验证双物理机、真实无线断流、传输速度或用户规模。
