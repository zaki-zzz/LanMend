# Compact receive · 单文件断点接收

Use **Receive → Compact receive** in a desktop source build, or run
`lanmend receive-compact DEST` and paste the invitation on standard input.
Choose a new filename in a directory you control. To resume, select the
same path through History or repeat the command with a fresh invitation.
The sender uses ordinary `send`. Beta 7 receivers lack this option.

在源码版桌面的**接收**页勾选**单文件断点接收**，或执行
`lanmend receive-compact DEST` 后粘贴邀请。首次选择自己管理的目录和未占用的文件名。
续传时从历史记录点击继续，或用相同路径和新邀请重复命令。发送方仍用普通发送。
Beta 7 接收端暂未提供此选项。

| Stage / 环节 | Ordinary / 普通 | Compact / 单文件 |
|---|---|---|
| Receive / 接收 | Separate 4 MiB files / 独立分块 | Offset writes in one private file / 按最终偏移写入 |
| Resume / 续传 | Rehash blocks / 重验分块 | Rehash synced, registered ranges / 重验已同步并登记的区间 |
| Publish / 完成 | Assemble a second file / 另拼一份成品 | Read back, verify, link the same file / 读盘核验后硬链接同一个文件 |

Allow room for a whole file plus metadata. Sparse allocation depends on the
volume. The new option requires hard links, stable file identities and a
writable local ledger. Keep the private `.lanmend-…` file and the ledger
together. Do not edit either or share the working directory. Disk space used
by older checkpoints is separate. A different source needs a different
destination. For local donors, moving a checkpoint or offline completion,
choose ordinary receive from the start. Skipped requests reveal matches to
the sender, so use a trusted peer.

预留一份文件和元数据的空间。实际稀疏分配取决于文件系统，需要硬链接、稳定的文件标识和
可写的本机账本。保留私有的 `.lanmend-…` 文件和账本。不要改动或共享工作目录。
旧断点单独占空间。换源文件请另选目标。需要本地副本、换盘或离线补齐时，从一开始
选择普通模式。跳过的请求会让对方知道哪些内容已匹配，请只连接可信发送方。

### Lost the task database? · 任务数据库丢了？

If you still have the stopped receiver's working file, keep the original
untouched. A [separate copy can act as a donor](HANDOFF.md) in a new
ordinary recovery with a trusted sender. This takes extra disk space.

若仍有已停止接收的临时文件，保留原件不动。可在普通模式下把[另一份拷贝用作本地副本](HANDOFF.md)，
与可信发送端重新连接。请预留额外空间。

## Check the result · 验证结果

With Go, CGO, a C compiler and Python 3.10+, from the repository root
(replace `./lanmend` with `./lanmend.exe` on Windows), run

```sh
go build -trimpath -tags cli -o ./lanmend .
python -I -B checks/compact_restart.py ./lanmend --out restart.json
```

The test kills its own receiver, flips one bit in a committed range, starts
a new sender and checks the recovered file. The [Windows receipt](compact-win.json)
records a 128 MiB + 65,537 byte input. The committed blocks were **2 and 3**,
not a prefix. Only block 3 survived the edit. The receiver reused 4,194,304
bytes and fetched 130,088,961 bytes. Scheduling can change the saved ranges.
`python reproduce.py` recomputes the fixture and the damaged range from this record.

测试只终止自己启动的接收进程。Windows 回环实测文件长 128 MiB 加 65,537 字节。
强退时账本已登记第 2、3 块（从 0 起算）。改坏第 2 块的一个比特后，重启发送端。
接收端仅复用完好的第 3 块，补收 130,088,961 字节，成品摘要一致。调度会影响实际
保存的分块。`python reproduce.py` 可离线重算样本、损坏位置和复用量。

The [quota test](../.github/workflows/compact-space.yml) uses the same
128 MiB input and executable for both modes on a private 132 MiB Linux
tmpfs. Sender, ledger and reports are outside this limit. It requires a
real assembly error in ordinary mode, then an interrupted compact transfer
that publishes the original inode. This measures a controlled filesystem
limit, independent of throughput, power failure and physical Wi-Fi testing.

[限额测试](compact_space.py)在 Linux 独立的 132 MiB 内存盘上，以同一份 128 MiB
样本和同一程序比较两种模式。源文件、账本和回执位于盘外。普通拼装必须实际报空间
不足，单文件接收强退续传后必须原位发布。吞吐、断电与双机无线网络需分别实测。

### How much must fit? · 目标盘需要多少空间

The [Linux capacity comparison](https://github.com/zaki-zzz/LanMend/actions/runs/52098706402)
used a 132 MiB tmpfs with identical 128 MiB input and the same binary.
Ordinary receive verified all 32 blocks and failed to assemble with ENOSPC.
Compact receive resumed 8 MiB after forced termination and completed in
the original working file. The [PR run](https://github.com/zaki-zzz/LanMend/actions/runs/52098421982)
gave the same outcome. Each test started from an empty volume.

Linux 限额 132 MiB，两种模式分别从空盘开始接收同一个 128 MiB 文件。
普通模式验证完 32 块后拼装报空间不足。单文件模式遭强退后复用 8 MiB，
原位完成。合并前后两次结果一致。发送端、账本和回执在卷外。

| Test / 测试 | Windows | Linux | macOS |
|---|---:|---:|---:|
| Compact committed → intact MiB, both runs / 两轮单文件已登记 → 完好 | 8 → 4 | 8 → 4 | 8 → 4 |
| [PR](https://github.com/zaki-zzz/LanMend/actions/runs/52098421994) ordinary → two donors MiB / 分块模式补传 | 128 → 16 | 132 → 16 | 128 → 16 |
| [Main](https://github.com/zaki-zzz/LanMend/actions/runs/52098706533) ordinary → two donors MiB / 分块模式补传 | 128 → 16 | 128 → 16 | 136 → 20 |

The first row covers one deliberate bit change after a crash on a
128 MiB + 65,537 byte sample. The last two rows cover a separate 256 MiB
[interruption trial](FIELD.md) using ordinary storage. On the merged macOS run,
120 MiB of checkpoints survived, leaving 20 MiB to receive with the donors.
Concurrency means the same number of complete blocks need not survive a cut.
[Both sets of reports](compact-hosted.json) retain all outcomes.

首行是强退后改坏一位的结果。后两行是独立的 256 MiB 普通模式截断测试，
分别使用原断点、原断点加两份副本。并发落盘顺序有差异。合并后 macOS
只保住 120 MiB，加入副本后补传 20 MiB。各轮均用本机回环。

### 10 GiB on NTFS · Windows 大文件实测

Use [the scale script](compact_10g.py) only on a scratch volume with more
than 32 GiB free. It creates a new temporary folder, runs the receiver twice,
and removes its synthetic files on exit. Use a trusted build of LanMend.exe.
The [record](compact-scale.json) came from Windows x64 at commit
[17dc8795](https://github.com/zaki-zzz/LanMend/commit/17dc87954320d5b4425ec7da16ecd963aa6aaafa).

```powershell
python -I -B checks/compact_10g.py .\LanMend.exe D:\scratch trial.json
```

| Measurement / 实测项 | Bytes / 字节 |
|---|---:|
| File / 文件逻辑长度 | 10,737,483,777 |
| Allocated after termination / 强退后文件分配量 | 2,151,677,952 |
| Registered and synced / 已同步登记 | 2,147,483,648 |
| Reused after one corrupt block / 损坏一块后的复用量 | 2,143,289,344 |
| Received on retry / 续传补收 | 8,594,194,433 |
| Allocated after completion / 成品分配量 | 10,737,483,777 |

The receiver reused 511 of 512 recorded ranges. It fetched damaged block
256 again. The output retained the original staging identity, with the
expected SHA-256. Windows reported a sparse file. [GetCompressedFileSizeW](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-getcompressedfilesizew)
measures the data allocation at two instants. It excludes the separate ledger,
and neither observation is a peak measurement. This run took 286.433 seconds
including generating the file and rechecking the output. Fast offline replay
verifies the accounting and pinned digest without regenerating 10 GiB.

请在剩余空间超过 32 GiB 的 NTFS 测试盘上运行。脚本临时生成样本，
只强退自己的接收进程，改坏从 0 开始编号的第 256 块，再用新邀请继续。
512 个已登记块中复用 511 个，最终文件身份未变，整份摘要通过。两次测量为
文件本身的分配量，未计入账本、未测峰值。含生成数据和复核用时 286.433 秒。
`python reproduce.py` 只复核存档摘要和字节账。
