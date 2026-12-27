# Desktop build identity · 桌面构建标识

[Beta 7](https://github.com/zaki-zzz/LanMend/releases/tag/v0.1.0-beta.7) ships Relay.exe, Relay.app and relay. These names still apply when following its instructions. The candidate uses LanMend.exe, LanMend.app and lanmend. The macOS bundle ID stays `io.github.zaki-zzz.lanmend` and the Fyne preferences ID stays `lab.starlab.relay`. Keep the old state directory. A new name needs no database conversion.

旧包继续使用原文件名。新版 Windows 为 LanMend.exe，macOS 为 LanMend.app，Linux 为 lanmend。保留 macOS 包标识和局域网权限说明。原有偏好设置、断点、数据库、文件锁、服务名和邀请格式均保留。无需移动数据。

## Candidate · 候选程序

Use the Go, C and Fyne prerequisites in the platform workflows, Python 3.10+ and an unused output directory. On Windows x64 add MinGW windres to PATH. The macOS runner prepares a separate GLFW module first. Use the matching build below, once per fresh checkout.

准备 Go、C、Fyne 和 Python 3.10 以上版本。默认输出目录 desktop 必须尚不存在。Windows x64 需 MinGW windres。macOS 先按[工作流](../.github/workflows/mac-window.yml)准备兼容模块。每个平台只执行对应的一组命令。

~~~powershell
python checks/build_desktop.py
./checks/verify_version.ps1 desktop/LanMend.exe
./desktop/LanMend.exe --version
~~~

~~~sh
# Linux
python3 checks/build_desktop.py
./desktop/lanmend --version

# macOS, after preparing .mac-build/compat.mod
python3 checks/build_desktop.py --mac-compat
./desktop/LanMend.app/Contents/MacOS/lanmend --version
~~~

To keep an old command in an interactive shell, use `Set-Alias relay (Resolve-Path ./desktop/LanMend.exe).Path` in PowerShell or `alias relay="$PWD/desktop/lanmend"` on Linux. For scripts, point the executable path at the new file. The build never replaces an installed program.

旧命令可用上述当前会话别名。自动化脚本请直接指向新程序路径。构建不覆盖已安装程序。

## Windows sample · Windows 样本

On 2026-12-27 the four string fields in [the receipt](identity-win.json) were empty on the public Beta 7 binary. The local candidate supplied all four. The file is unsigned. The SHA-256 refers to this local build only. Building a new commit can embed a different VCS revision.

2026 年 12 月 27 日实测，公开 Beta 7 的产品名、产品版本、文件版本、原文件名均为空，本地候选程序四项齐全。该程序尚未签名。摘要只对应本次本机构建，其他提交会嵌入不同的版本控制信息。

[Beta 3](https://github.com/zaki-zzz/LanMend/releases/tag/v0.1.0-beta.3) paused at 128 MiB of a disposable 256 MiB sample. Each case starts from a fresh checkpoint. Values below are **reused MiB** on one Windows machine. SHA-256 matched the target in all six runs. The opt-in mode uses existing 4 MiB blocks. The CDC lab remains separate.

以下为单台 Windows 电脑回环实测。每次用 Beta 3 暂停于 256 MiB 的一半，候选程序接续，每格为复用 MiB。六次成品均通过 SHA-256 校验。这里使用原有 4 MiB 分块，CDC 实验另计。

| Mode / 模式 | Time only / 只改时间 | First byte / 改首字节 | Last byte / 改末字节 |
|---|---:|---:|---:|
| resume | 128 | 0 | 0 |
| resume-updated | 128 | 124 | 128 |

Replay the archived measurements with `python reproduce.py`. For a fresh local run use the pinned Windows Beta 3 archive. Both commands start real processes on loopback and create temporary files.

执行 `python reproduce.py` 可离线核对回执。以下命令需提供原版 Beta 3 压缩包，会实际启动进程并写入临时样本。

~~~powershell
python checks/version_boundary.py LanMend-windows-amd64.zip --receiver desktop/LanMend.exe
python checks/version_boundary.py LanMend-windows-amd64.zip --receiver desktop/LanMend.exe --updated
~~~
