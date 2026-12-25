# A changed source, the same destination
# 源文件改过，还能接着传吗？

[Compare rsync on two data patterns / 与 rsync 对照](BASIS.md)

[Windows measurements / Windows 原始数据](versions-win.json) · [Run it / 脚本](version_boundary.py) · [Previous two-version test / 保留两个版本](CHANGED.md)

We paused the 256 MiB sample after 32 blocks (128 MiB) with both sides on beta 3. We stopped both processes and made one of the changes below. Each resume used a fresh invitation, a beta 3 sender and the same vacant destination. The receiver ran with the original release or a local Windows CLI build. Each table entry is newly received file payload in MiB on one loopback run.

第三版双端传输 256 MiB 样本，保存 32 块共 128 MiB 后暂停。关闭两端进程，按表中方式改动，重开后用新邀请和原来的空目标路径继续。发送端固定为第三版，接收端分别使用旧发布包和本地构建的 Windows 命令行程序。每格为一次单机回环实测中新接收的文件内容，单位 MiB。

|Change / 变化|Saved blocks still matching / 旧块匹配数|Beta 3 / 第三版|New default / 新版默认|Opt in / 开启复用|
|---|---:|---:|---:|---:|
|Only modification time +10 s / 修改时间加十秒|32|128|128|128|
|Flip first byte / 改首字节|31|256|256|132|
|Flip last byte / 改末字节|32|256|256|128|

For byte edits we preserved the source name, length and modification timestamp. Each run independently checked the completed file against the new source. We then moved that output aside, restored the original source and reopened the old receiver. All six restorations reused 128 MiB, received 128 MiB and verified both files. The numbers exclude protocol traffic, disk writes and time. These are restarts between transfers on one computer.

改字节的两组保持文件名、长度和修改时间相同。每次均独立核对新版本成品，随后移开成品、恢复原始源文件，再用旧接收端继续。六次恢复原件均复用 128 MiB、新收 128 MiB，两份成品校验通过。数字只计算文件内容。测试在同一台电脑上重开进程，不含传输期间修改文件。

## Desktop builds · 桌面程序复测

[Receipts / 逐次记录](versions-hosted.json) · [Windows and Ubuntu controls / 两平台旧版对照](https://github.com/zaki-zzz/LanMend/actions/runs/51814250316) · [Windows](https://github.com/zaki-zzz/LanMend/actions/runs/51815166173) · [Linux](https://github.com/zaki-zzz/LanMend/actions/runs/51815163273) · [macOS 15 arm64, all three modes / Mac 三组](https://github.com/zaki-zzz/LanMend/actions/runs/51818402057)

On Windows, Ubuntu and macOS 15, each of the nine cells above reproduced the same payload and file SHA-256 using the published beta 3 archive for that OS and the desktop receiver built from [ed3b1a3](https://github.com/zaki-zzz/LanMend/commit/ed3b1a393b503cba63160fd1ee09b325916e2f26). All six returns per platform reused 128 MiB and verified the original and changed copies. We repeated the opt-in column on a local Windows host with the downloaded Windows binary. Its receipt matched the hosted run. Each transfer ran on loopback. No external testers are counted.

Windows、Ubuntu 与 macOS 15 各复测表中九格，基线使用对应系统的第三版发布包，升级后的接收端为 ed3b1a3 的桌面构建。每格接收字节数和成品 SHA-256 都与表中实验相同。各平台六次切回原件均复用 128 MiB，原件和改动版校验通过。将云端 Windows 程序下载到本机重跑开启复用的一列，记录与云端一致。所有测试均在单机回环上完成。

## How to try it · 使用方法

For one trusted transfer, select **Reuse matching blocks from older versions** or run **relay resume-updated OUTPUT** with the new invitation on standard input. The switch resets after starting. A sender may infer which blocks were skipped. Keep it off when that matters. The default receive and resume commands still restrict reuse to the same file digest.

接收端勾选 **复用旧版本中内容相同的分块**，或执行 **relay resume-updated 目标路径**，从标准输入读取新邀请。选项启动后自动清除。发送方可从跳过的请求推测哪些内容已经存在，仅对可信发送方启用。默认操作仍只复用完整摘要相同的版本。

For each missing block, check the same block number in up to three prior checkpoint directories from the last 32 other local registrations for this exact destination. Copy only a matching length and SHA-256 into a separate file in the new checkpoint. Keep older blocks intact. Verify the whole result before committing it. Unchanged bytes shifted to other offsets may need to travel again. Preserving older checkpoints can use extra disk space.

在同一保存路径最近登记的 32 条其他版本记录中，最多打开三个旧暂存目录。当前版本缺块时，按相同块号检查旧版本，长度与 SHA-256 同时符合才复制进新缓存。旧块保持原样，组装后再次验证整份文件。移动到其他偏移的相同内容仍可能需要传输，保留多份缓存会占用额外磁盘空间。

[Syncthing](https://docs.syncthing.net/v1.27.7/users/syncing.html) already reuses matching blocks and [rsync](https://download.samba.org/pub/rsync/rsync.1) supports partial directories. This test measures a receiver upgrade that keeps older paused copies usable with the existing sender. 分块复用与保留中间文件已有先例。这里测的是只升级接收端，切换源文件版本后仍能回到先前的暂停进度。

~~~sh
python checks/version_boundary.py BETA3_ARCHIVE
python checks/version_boundary.py BETA3_ARCHIVE --receiver NEW_BINARY
python checks/version_boundary.py BETA3_ARCHIVE --receiver NEW_BINARY --updated
~~~

Use an archive for the current OS from [beta 3](https://github.com/zaki-zzz/LanMend/releases/tag/v0.1.0-beta.3), Python 3.10+ and a private work directory with 2 GiB free. The script verifies the pinned download before extracting the executable. 请使用当前平台的第三版压缩包、Python 3.10 及以上版本和独占目录，预留 2 GiB。脚本先核对压缩包摘要。

AI-assisted implementation and tests. 实现及测试有 AI 辅助。
