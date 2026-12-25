# Kill the sender while the receiver is writing
# 传到一半，强制结束发送进程

[Run / 运行](https://github.com/zaki-zzz/LanMend/actions/runs/51822592536) · [Receipts / 收据](interop-wsl2.json) · [Driver / 脚本](interop.py) · [Workflow](../.github/workflows/interop.yml) · [Release / 下载](https://github.com/zaki-zzz/LanMend/releases/tag/v0.1.0-beta.4)

**Ubuntu → Windows** worked over the private IPv4 network between a WSL 2 guest and its Windows host. The driver verified both beta.4 archive digests before running their command-line tools. It checked each finished 256 MiB file against a known SHA-256. The three rows show file payload in MiB, one observation per row.

**Ubuntu 发、Windows 收**通过了三项验证。测试在同一台云端 Windows 主机和 Ubuntu 22.04 的 WSL 2 虚拟机之间通过私有 IPv4 传输。脚本先核对第四版两个下载包的摘要，再调用包内命令行工具。每个 256 MiB 成品都与预先记录的 SHA-256 一致。每行测试一次，数字为文件内容量，单位 MiB。

|Scenario / 操作|Reused / 复用|Received / 新收|
|---|---:|---:|
|Pause at 128, flip byte zero, opt into reuse / 暂停后改首字节并允许跨版复用|124|132|
|Move the edited output aside, restore the original / 移走新版成品，切回原版|128|128|
|Fresh destination, kill sender mid-transfer, reconnect / 新路径传输中强制结束发送进程，再重连|136|120|

In the third test, Windows reported 128 MiB of progress when the driver requested a kill of the Ubuntu sender. The receiver exited with an error and left no final file. The driver restarted both programs with a fresh invitation and the same destination. The 136 MiB in the receipt is the amount verified on restart. Concurrent transfers can make progress between the trigger and process exit. It can vary on another run.

第三次试验在 Windows 报告 128 MiB 时发出终止指令。接收端报错退出，目标位置没有成品。两端重开后用新邀请恢复到同一个路径。136 MiB 是重启时重新验证通过的量。发出指令到进程实际退出期间，并发传输仍可能推进，复跑的数值可能不同。

**Windows → Ubuntu remains unverified.** The [first run](https://github.com/zaki-zzz/LanMend/actions/runs/51820010967) failed in the receiver during the initial half-transfer. In the follow-up, a six-second TCP probe from Ubuntu to the Windows sender returned code 11, so the reverse transfer was skipped. The cause is unresolved. A green run covers guest send and the reachability check. It does not establish two-way connectivity, physical-device performance or user adoption.

**反向尚未通过。** [首次运行](https://github.com/zaki-zzz/LanMend/actions/runs/51820010967)在首次暂停前接收失败。复跑时，Ubuntu 向 Windows 发送端建立 TCP 连接，设置了六秒超时，返回码为 11，跳过反向传输。具体原因待查。绿色状态覆盖正向传输与连接检查。双向互通、两台实体电脑和外部用户仍需分别验证。

To repeat, dispatch the linked workflow on a disposable Windows runner. To check only the Windows loopback path, place both untouched release archives in one folder and run `python checks/interop.py --local FOLDER` from the repository root on Windows.

复跑可在一次性 Windows 运行器上手动触发工作流。单机自测可将两个原始压缩包放在同一目录，在 Windows 仓库根目录执行 `python checks/interop.py --local 压缩包目录`。该命令只测 Windows 本机回环。
