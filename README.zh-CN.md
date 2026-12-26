# LanMend · 换个文件夹也能接着传

[English](README.md) · [下载第七版](https://github.com/zaki-zzz/LanMend/releases/tag/v0.1.0-beta.7) · [交互演示](https://zaki-zzz.github.io/LanMend/move/?zh) · [桌面与命令行指南](checks/SAVE-ELSEWHERE.md)

**发送方已经下线？** 在 **历史 → 刷新 → 离线补齐** 中检查断点，还可以选一份本地副本，凑齐所有分块就能校验并保存。[第七版操作指南和三平台实测 →](checks/OFFLINE-FINISH.md#zh)

[**从文件中间剪掉 98,304 字节，还能补回来吗？→**](https://zaki-zzz.github.io/LanMend/rescue/?zh#gap) 拖动滑块，试一次恢复，再多剪一个字节。只要提前存好配套修复页，断网后也能修复一处连续缺段，无需告诉程序从哪里剪的。用同一份恢复数据做 256 组对照，旧版修好 63 份，新版修好 256 份。[查看实测](checks/GAP.md#zh) · [升级旧修复页](https://zaki-zzz.github.io/LanMend/rescue/?zh#upgrade)

[**为什么坏六块反而比坏两块好修？→**](https://zaki-zzz.github.io/LanMend/rescue/?zh) 先点「同组坏两块」，再点「加入第二份副本」。下载时顺手存一份[第六版修复页](https://zaki-zzz.github.io/LanMend/rescue/?zh#beta)，以后断网也能在浏览器里修复对应的压缩包。三个修复页各自都不到原包的 1%。仅从末尾截短时，[最多能补回 96 KiB](https://zaki-zzz.github.io/LanMend/rescue/?zh#tail)。[用 GitHub Actions 给自己的项目生成修复页](checks/RESCUE.md#publish)

[**同一块损坏，补 2 字节还是 4 MiB？→**](https://zaki-zzz.github.io/LanMend/repair/?zh&spots) 点「生成补片并验证恢复」，再点「再加一处同错」。两个样本都只有两个字节不同。原件方会核对其余内容，决定能否只发这两个字节。算上清单和请求，两次分别要传 **599 字节**和 **4,194,901 字节**。[复算对照](checks/SPOTS.md) · [反馈样本结果](https://github.com/zaki-zzz/LanMend/issues/new?template=spots.yml)

[**两份文件都坏了，用 117 字节的补片修好 →**](https://zaki-zzz.github.io/LanMend/repair/?zh) 浏览器会生成 12 MiB 加 117 字节的样本。先点「只留 A」，再点「合用 A + B」和「生成补片并验证恢复」。保存这个网页后也能离线处理自己的文件，需要来自完好原件的可信清单。[操作与实测](checks/OFFLINE.md)

**原盘快满了？** 把原断点留在原地。在 **历史 → 刷新 → 换位置续传** 中指定新路径，粘贴同一文件的新邀请。LanMend 会核验两处已有的分块，算出还要补传多少。确认后才请求文件块。

[![两份断点合起来复用 224 MiB，31 MiB 的上限拦住 32 MiB 的补传](move/preview-zh.png)](https://zaki-zzz.github.io/LanMend/move/?zh&case=both)

**试试把上限从 31 MiB 调到 32 MiB。** [本机回环实验](checks/two-places.json)里预先布置了两份有重叠的断点，其中一份坏了一个字节。256 MiB 的文件有 224 MiB 能在本地通过校验，完成后原断点保留。上限只计本次请求的文件数据，建连和读取清单仍有流量。

Windows x64 · Ubuntu 22.04 及以上 x64 · macOS arm64。先核对 SHA256SUMS.txt。预览包未签名，仅在可信局域网使用。保留两块盘的连接，新位置预留两份文件和额外开销的空间。应用名为 Relay。

[**用两台电脑试一次**](https://zaki-zzz.github.io/LanMend/move/?zh&case=clean#walk) · 暂停一次，重开两端应用，换个文件夹，查看复用量和新接收量是否各为 128 MiB。

[**上限设成 0 也能完成吗？**](https://zaki-zzz.github.io/LanMend/move/?zh&case=full) 两个 Windows 分区各有互补的一半，两个方向都通过了整份校验，没下载任何文件块。发送端仍要在线提供清单。[复现实验](checks/SAVE-ELSEWHERE.md#volumes)

## 此前的测试与指南

[第五版双机快测](https://zaki-zzz.github.io/LanMend/trial/?zh&quick) · [保存路径与流量实测](checks/DESTINATIONS.md) · [文字步骤](TESTING.md)

**组装到一半意外退出？** 第五版重新接收同一个文件时，会核对并清理自己登记的组装残件。原分块继续使用。请保持保存路径不变，预留两份文件的空间。[两次强制退出实测](checks/ASSEMBLY.md)

**暂停后源文件改了** · 第五版接收端可勾选“复用旧版本中内容相同的分块”，也可执行 `relay resume-updated 输出路径`。仅对可信发送方启用，对方可能通过未请求的分块推测你已有的内容。使用原来的保存路径，目标文件名要空着。发送端可以继续用第三版。[原理与实测](checks/VERSIONS.md)

[Ubuntu 与 Windows 双向实测](checks/INTEROP.md) 传输时强制结束发送进程，两个方向重连后都复用 136 MiB，补传 120 MiB。Windows 发送时，云端测试机需要临时允许 WSL 2 虚拟机连接。

[和 rsync 比，谁传得更少？](checks/BASIS.md) 保留前半段后改末字节，rsync 在重复演示文件上只传 775,552 字节，低重复文件上传 134,223,232 字节。LanMend 两次都传 134,217,728 字节。

双机接力 · [发送端步骤](https://zaki-zzz.github.io/LanMend/trial/?zh#sender) · [接收端步骤](https://zaki-zzz.github.io/LanMend/trial/?zh#receiver)

选好自己的角色，就能复制另一台电脑的操作指南。Relay 邀请请另外私发。

用可信局域网在两台电脑间传文件或文件夹快照，无需注册。中断后，重新分享同一源文件，用新邀请恢复到原路径。收据分别列出复用了多少、又收了多少。应用和可执行文件沿用开发名 Relay。

[**免安装体验 1 MiB 样本修复 →**](https://zaki-zzz.github.io/LanMend/?zh#lab) 在缓存中改动四个字节，刷新后查看需要补收多少。对照 [Windows 和 Linux 桌面实测](checks/FOUR.md)。无需自己的文件。

## 先看一次恢复

- **一台电脑**　打开 Relay，在右上角切到中文，进入“单机试跑”，点击“开始单机试跑”。预留 256 MiB 临时空间。应用生成 64 MiB 样本，传到约一半时中断，再用新邀请恢复并校验。复用量与新收量相加应为 64 MiB。完成或取消后自动清理，强制退出可能留下临时文件。[单机反馈](https://github.com/zaki-zzz/LanMend/issues/new?template=local5.yml)
- **两台电脑**　在向导里生成 256 MiB 样本。先完整传一次。第二次换一个空目标路径，在接收端勾选试用暂停。传到 128 MiB 后重开双方应用，用新邀请继续第二次传输。缓存完好时预期各有 128 MiB 复用和新收。[双机反馈](https://github.com/zaki-zzz/LanMend/issues/new?template=trial5.yml)
- **打不开应用**　预览包未签名，macOS 包未经公证。系统拦截请保留防护。[启动反馈](https://github.com/zaki-zzz/LanMend/issues/new?template=launch5.yml)

试跑不会自动上报。GitHub 反馈会公开账号和选项，请勿附带邀请、路径或日志。

## 损坏会多传多少

同样改动 32 字节，只影响一个缓存块时多收 4 MiB，分散在 32 个块时多收 128 MiB。双端升级与同版重开各跑 8 组，16 份成品均通过 SHA-256 校验。[数据与复现脚本](checks/SCATTER.md) · [早期升级测试](checks/UPGRADE.md) · [双容器测试](checks/BRIDGE.md) · [暂停期间换了文件怎么办？](checks/CHANGED.md)

## 传自己的文件

预览阶段使用非敏感副本、双方可信的 IPv4 私网和自己独占的目录。发送端选择文件和接收方能访问的本机 IP，开始分享后私下发送邀请。邀请携带访问凭据并固定临时 TLS 证书，发送端运行期间最长有效一小时。完成后停止分享。局域网发现只显示地址。

接收方选目录、确认完整目标文件名、粘贴邀请后接收。恢复时在同一个系统账号下，从历史记录刷新并选回原目标路径，再粘贴新邀请。历史最多列出 50 个目标。发送端保持文件不变，内容变化会建立新缓存。

支持最大 256 GiB 的普通文件或无压缩 ZIP 快照。接收端至少预留两份文件空间及文件系统和数据库开销。发送文件夹还需临时存放压缩包，拒绝符号链接及特殊文件。接收方保存为 ZIP，按需自行解压。

发送端按 4 MiB 分块预计算摘要。接收方重查旧块，仅下载缺失和损坏的块，组装并校验整份文件。完成后通过硬链接发布，目标文件须不存在，所在文件系统须支持硬链接。

Ubuntu 22.04 x64 需要桌面 OpenGL 库和 Wayland 客户端运行库（libwayland-client0）。

## 编译与脚本

使用 Go 1.27.5、C 编译器和工作流中的 Fyne 依赖。桌面版运行 `go build -o relay .`，命令行版运行 `go build -tags cli -o relay-cli .`。用 `go test ./...` 运行测试。macOS 的 [兼容构建](.github/workflows/mac-window.yml) 在独立模块中先试原像素格式，再试兼容格式。

| 命令 | 用途 |
|---|---|
| `relay send INPUT [LOCAL_IP]` / `relay send-folder DIR [LOCAL_IP]` | 分享文件或目录快照，标准输出为私密邀请 |
| `relay receive OUTPUT` / `relay resume OUTPUT` | 从标准输入读取一行邀请，返回 JSON 收据 |
| `relay plan-from OLD NEW` | 核验两处断点并预估，标准输入读取邀请 |
| `relay resume-from OLD NEW MAX_MiB` | 重新核验后限额补传，标准输入读取邀请 |
| `relay trial-pause OUTPUT` | 让向导样本在 128 MiB 处暂停 |
| `relay list` / `relay discover` | 列出本地进度或发现局域网地址 |
| `relay pause OUTPUT` / `relay cancel OUTPUT` | 请求在检查点停止，保留分块，邀请仍有效 |
| `relay verify FILE` | 计算整份文件的 SHA-256 |
| `relay doctor --json [WORKDIR]` / `relay benchmark --json [WORKDIR]` | 检查写盘、硬链接和数据库，或单机跑一次恢复 |

开发与测试使用 AI 辅助。
