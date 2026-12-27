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
