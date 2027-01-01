# Recover four missing pages beyond the search window · 从文件尾找回窗口外的四页

[Download the native ZIP / 下载对应平台的 ZIP](https://github.com/zaki-zzz/LanMend/releases/tag/fine-cli-2) · [Source and controls / 源码与对照](https://github.com/zaki-zzz/LanMend/blob/main/checks/END.md)

Choose the **LanMend-fine-cli-2** ZIP matching your system and Python architecture.
`amd64` covers Intel/AMD x64. `darwin` means macOS.
Use a local disk, extract the **entire ZIP** and open a terminal next to **Try.py**.
Run one command with Python 3.10 or newer. No pip, Go, internet or second machine needed.

下载文件名以 **LanMend-fine-cli-2** 开头、系统和 Python 架构匹配的包。
`amd64` 对应 Intel 或 AMD 的 x64，`darwin` 对应 macOS。
把 **整个 ZIP 解压到本地磁盘**，在含 **Try.py** 的目录打开终端。
以下命令二选一。只需要 Python 3.10 以上版本（含 3.10），可断网运行。

| System / 平台 | Run / 命令 |
| --- | --- |
| Windows | `py -3 -IB Try.py` |
| macOS / Linux | `python3 -IB Try.py` |

Look for **LanMend fine-cli-2** and **PASS 4/4**. The first line identifies the
build. The embedded CLI still reports the source tree's Beta 8 version.
The older desktop ZIP and GitHub's automatic source archives lack this ready-to-run kit.

首行显示 **LanMend fine-cli-2** 和构建提交，末尾应出现 **PASS 4/4**。
程序的 `--version` 仍沿用仓库内的 Beta 8 标识。旧版桌面包和 GitHub 自动生成的
源码压缩包都没有这套可直接实跑的文件。

## What happens · 实跑内容

A local sender offers one synthetic 4 MiB file. Two copies have different
damage. Copy B starts after an extra header. The receiver previews the
remaining file bytes, tests a budget one byte too small for each positive
amount, then recovers at the exact limit. It checks all four output hashes
and verifies that the donors stayed unchanged. Temporary test files are
removed after the run. No personal files or other computers are needed.

同机发送端提供一个 4 MiB 合成文件。A 和 B 两份副本受损位置不同，B 还多了文件头。
接收端先预估补传量。若需补传，先验证少给一个字节会被拒绝，再按精确限额运行。
程序核对输出和两份副本的 SHA-256，完成后清理临时文件。全程使用本机回环地址。

Compare the file bytes in the last row. **CLI 1** comes from the archived
Windows run in `checks/end-win.json`. **CLI 2** runs on your machine.
The remaining columns in the terminal show CLI 2 measurements.

查看最后一行的正文补传量。**CLI 1** 列来自 `checks/end-win.json` 中的 Windows
旧版实测回执，**CLI 2** 列为本机实跑结果。终端中其余测量列均来自新版。

| Case / 场景 | Header / 文件头 (B) | CLI 1 (B) | CLI 2 (B) |
| --- | ---: | ---: | ---: |
| Complementary damage / 互补损坏 | 65,536 | 0 | 0 |
| One shared bad page / 同一页损坏 | 65,536 | 4,096 | 4,096 |
| Window edge / 窗口边界 | 131,072 | 0 | 0 |
| One byte beyond / 越界一字节 | 131,073 | 16,384 | 0 |

In the last case the shared page falls just outside the 128 KiB search
radius. It sits the same distance from the end of both copies. CLI 2 tries
that position and verifies each page against the sender's map. A missed
window can cost one extra local chunk read. Changing the length of the
trailing data can make this step fail.

最后一组中，共有页刚好超出 128 KiB 搜索半径，但在两份副本中距文件尾的字节数
相同。新版据此推算位置，再按发送端的映射表逐页核验。窗口未命中时，本地可能
多读一个块。若页后数据的长度改变，这个方法可能失效。

Every preview also receives 2,936 map bytes. A zero in the file column
still requires the sender, maps, manifest and protocol messages. These
four runs exercise a single fixture. They measure neither speed nor total traffic.

每次预览另有 2,936 字节映射表。即使正文补传为零，仍需要在线发送端、映射表、
清单和协议通信。四组均使用同一个合成样本，没有测量速度和总流量。

## If the trial stops · 运行遇阻

Check your Python launcher with `py -3 --version` or `python3 --version`.
The trial needs local loopback connections. If a file digest differs,
extract again without editing or converting line endings. The included
manifest detects extraction errors. Check the ZIP digest on the release page too.

先用上面的版本命令确认 Python 可用。实跑需要本机回环连接。随包清单能
检测解压错误。若摘要不符，请核对发布页 ZIP 摘要并重新解压，保留原换行符。

Check that Python sees the entire folder and that the operating system
allows the included unsigned program to run. On Unix use an extractor
that preserves executable permissions. If local policy blocks this binary,
use the source instructions below. Keep OS protections enabled.

确认解压完整，系统允许执行包内的未签名程序，且解压软件保留了执行权限。
若系统阻止运行，可按下方步骤从源码构建，保持系统保护设置不变。

From a clean checkout at the commit in BUILD.json with Go from go.mod,
a native C compiler, CGO enabled and Python 3.10+, run
`python -IB checks/fine_pack.py ../fine-output`. Choose a fresh output directory.
The build checks its own extracted archive. For an offline replay of stored
receipts only, run `python -IB checks/end_report.py` in the checkout.

从 BUILD.json 记录的提交检出干净源码，准备 go.mod 要求的 Go、原生 C 编译器、
启用 CGO 和 Python 3.10+，执行上面的打包命令，使用新的输出目录。
打包时会自动解压实测。仅复核历史回执可在仓库中运行最后一条命令。
