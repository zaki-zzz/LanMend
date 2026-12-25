# Kill the sender while the receiver is writing
# 传到一半，强制结束发送进程

[Bidirectional run / 双向运行](https://github.com/zaki-zzz/LanMend/actions/runs/51823686767) · [Receipts / 收据](interop-pair.json) · [Driver / 脚本](interop.py) · [Workflow](../.github/workflows/interop.yml) · [Release / 下载](https://github.com/zaki-zzz/LanMend/releases/tag/v0.1.0-beta.4)

The **Ubuntu 22.04 guest and Windows host** each sent and received the demo file over the WSL 2 private IPv4 network on one hosted runner. We verified both beta.4 download archives before running their command-line tools. Each completed 256 MiB file matched its expected SHA-256. Each cell shows **reused / newly received** file content in MiB for a single run.

**Ubuntu 22.04 虚拟机和 Windows 主机**在一台云端运行器上通过 WSL 2 私有 IPv4 网络互发样本。脚本核对了第四版两个下载包的摘要，调用包内命令行工具，并核验每个 256 MiB 成品的 SHA-256。每格按**复用量 / 新收量**列出一次测试的文件内容量，单位 MiB。

|Scenario / 操作|Ubuntu → Windows|Windows → Ubuntu|
|---|---:|---:|
|Pause at 128, flip the first byte, opt into reuse / 暂停后改首字节并允许跨版复用|124 / 132|124 / 132|
|Move the edit aside and restore the original / 移走新版成品，切回原版|128 / 128|128 / 128|
|New destination, kill the sender and reconnect / 新路径传输中强制结束发送进程，再重连|136 / 120|136 / 120|

In the third test the driver requested a kill when the receiver reported 128 MiB. Each receiver exited with an error and left no final file. With new invitations and the same destinations, both verified 136 MiB on restart. Workers can make progress before the sender exits, so that number can vary.

第三项在接收端报告 128 MiB 时发出终止指令。接收端报错退出，目标位置没有成品。两端重开后用新邀请恢复到原路径，两个方向都验证通过了 136 MiB。并发任务在发送进程退出前仍可能推进，复跑的数值可能不同。

## Why the reverse direction failed · 反向连接为什么失败

The [first attempt](https://github.com/zaki-zzz/LanMend/actions/runs/51820010967) failed before the pause. A [second attempt](https://github.com/zaki-zzz/LanMend/actions/runs/51822592536) recorded a [failed TCP probe](interop-wsl2.json). In the bidirectional run, Ubuntu tried the Windows sender's socket before each of five transfers. All five probes returned 11 with a five-second timeout. On the same sockets, all five returned 0 after allowing only the test executable, host address, current TCP port and guest address. The driver removed each rule. After the first removal, the still-running sender again returned 11 on a fresh connection attempt. This isolates the effect of the inbound rule on that runner. No process needed a change to its transfer protocol.

[首次](https://github.com/zaki-zzz/LanMend/actions/runs/51820010967)在暂停前失败，[第二次](https://github.com/zaki-zzz/LanMend/actions/runs/51822592536)留下了 [TCP 探测记录](interop-wsl2.json)。双向实验中，Ubuntu 连接 Windows 发送端前先探测，五次均在设置五秒超时后返回 11。临时入站规则仅匹配测试程序、主机地址、当次 TCP 端口和虚拟机地址。原端口复测五次都返回 0。每条规则都已删除。第一次删除后，发送程序仍在监听，新连接再次返回 11。这说明该运行器的入站配置影响了结果，传输协议没有改动。

The workflow now requires both directions, with any temporary rule confined to the disposable hosted runner. Local mode uses Windows loopback only. Two physical devices and outside volunteers remain separate checks.

工作流现在要求两个方向都通过。临时规则只用于一次性云端运行器，本机模式只测 Windows 回环。实体双机和外部志愿者试用仍需单独验证。

To repeat, dispatch the linked workflow on a disposable Windows runner. To check only the Windows loopback path, place both untouched release archives in one folder and run `python checks/interop.py --local FOLDER` from the repository root on Windows.

复跑可在一次性 Windows 运行器上手动触发工作流。单机自测可将两个原始压缩包放在同一目录，在 Windows 仓库根目录执行 `python checks/interop.py --local 压缩包目录`。该命令只测 Windows 本机回环。
