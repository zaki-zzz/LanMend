# When the last block arrives, can the file still fail?
# 分块都收齐了，为什么还是存不下？

[Ubuntu 22.04 run / 实验](https://github.com/zaki-zzz/LanMend/actions/runs/51841821985) · [Receipts / 原始数据](assembly-space.json) · [Driver / 脚本](assembly_space.py) · [Workflow / 环境](../.github/workflows/assembly-space.yml)

We stopped the receiver while it was putting together a **128 MiB** file, then restarted it at the same unused destination. Only the output and staging directory shared a **258 MiB** tmpfs. The source and job database were elsewhere. Both builds used the desktop binary's CLI over loopback in the same container, each with a fresh directory.

我们在接收端组装 **128 MiB** 文件时强制结束进程，重新启动后保存到原路径。成品与分块共用上限 **258 MiB** 的内存文件系统。源文件和任务数据库另存。两组都在同一个 Ubuntu 容器中，用桌面程序的命令行接口经本机回环传输，每组从空目录开始。

| Receiver / 接收端 | Partial assembly at exit / 退出时组装字节数 | Retry / 重试结果 |
| --- | ---: | --- |
| [Beta 4](https://github.com/zaki-zzz/LanMend/releases/tag/v0.1.0-beta.4) | 8,929,280 | ENOSPC · 32 blocks retained, destination absent / 空间不足，32 块仍在，未生成成品 |
| [06e093f](https://github.com/zaki-zzz/LanMend/commit/06e093f0149d708f22493a05363c5aabb769f99a) | 8,847,360 | SHA-256 matched · 128 MiB reused, zero new payload / 校验通过，复用 128 MiB，补传 0 字节 |

The blocks and the complete working copy need 256 MiB together. Either interruption left more than the remaining 2 MiB. Beta 4 started another copy alongside its abandoned one. The new receiver registers a random filename and file identity before writing data. On the next assembly for that version it checks the local record and reclaims the matching single-link file. It then assembles the file from scratch using the verified blocks. Control requests still use the network.

分块与完整组装文件合计需要 256 MiB，两次退出留下的残件都超过了余下的 2 MiB。第四版保留残件并另开一份文件。新版写数据前登记随机文件名和文件身份。下次组装同一版本时，程序只回收身份匹配、只有一个硬链接的已登记残件，再用校验过的分块从头组装。控制请求仍有网络开销。

## Two interruptions / 连续两次中断

On Windows with ample free space, both versions published the correct file. Beta 4 left 49,610,752 bytes behind. The new build left zero. Kill timing varies. Compare the total of the two partials with the remaining bytes in each run. [Windows measurements](assembly-win.jsonl) · [Hosted results](assembly-hosted.json) · [Windows CI](https://github.com/zaki-zzz/LanMend/actions/runs/51841061849) · [Linux CI](https://github.com/zaki-zzz/LanMend/actions/runs/51841061944) · [macOS CI](https://github.com/zaki-zzz/LanMend/actions/runs/51841061922/attempts/2)

Windows 空间充足时，两版都能完成。第四版残留 49,610,752 字节，新版为零。结束进程的时刻会波动，复现时请对照当次两份残件的大小和最终残留量。

[Three other Windows runs](assembly-keep-win.json) checked the original scratch, a different file at its name and a scratch with another hard link. Only the original single-link scratch was removed. The final SHA-256 matched in all three runs. [Tests](../assembly_test.go)

另做三组 Windows 测试。原残件被清理，同名替换文件和有第二个硬链接的文件都保留。三组整文件校验全部通过。

```sh
python checks/assembly.py /path/to/beta4/relay --baseline
python checks/assembly.py /path/to/new/relay
python checks/assembly_keep.py /path/to/new/relay
```

Use a private writable working directory with 1 GiB free. Each test creates its own temporary files and stops only its own children. Run the limited-space comparison in the workflow's disposable container. Keep two copies' worth of free space plus overhead for normal transfers. Use the same local account, source version and unused destination. Older unregistered fragments stay untouched. An unidentified file or a failed cleanup can still consume space. These tests cover process termination during assembly. Power loss and interruption after publication remain separate cases.

请在至少有 1 GiB 可用空间的个人目录运行。脚本只创建临时样本、结束自己启动的子进程。限容量对照使用工作流的一次性容器。日常接收仍需预留两份文件及额外开销，同一账号、同一文件版本、同一空目标路径才能按此流程恢复。旧版未登记的残件不会被自动删除。无法识别文件或清理失败时仍可能占用空间。断电及成品出现后再退出属于其他场景。

## Related reports / 相近记录

[Nextcloud #65408](https://github.com/nextcloud/server/issues/65408) describes chunks lost after an assembly timeout. [FileCodeBox #362](https://github.com/vastsa/FileCodeBox/issues/362) describes date-dependent resume failures and retained chunks. Our test isolates the additional working copy left after all blocks arrive.

Nextcloud 的报告涉及组装超时后丢失分块，FileCodeBox 的报告涉及跨天续传及分块残留。这里单独测量收齐分块后多出来的组装文件。
