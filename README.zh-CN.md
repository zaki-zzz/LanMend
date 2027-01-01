# LanMend

**局域网传到一半，硬盘满了？换个盘接着传。** LanMend 核对两块盘上已有的文件块，只补传缺的部分。

**[断点里只坏了一个字节](checks/REPAIR.md#中文)** · 8 MiB 文件回环实测中，`resume-from` 补传 4 MiB，`repair` 补传 4 KiB，每次扫描另取 3,096 字节映射表。其余四组正文持平。运行 `python -IB checks/test_repair_replay.py` 离线复算，构建新命令行程序可重跑传输。

**[盘上有 17 个块文件，为什么只算 16 个？](checks/RESTART.md#中文)** 虚拟断链预试留下一个空文件。另做三次 Linux 虚拟机试验，256 MiB 文件在不同进度中断，重启后分别补传 192、128、64 MiB。改坏一个有效块中的一个字节，每次均多传 4 MiB。运行 `python -IBS checks/restart_checks.py` 可复算记录。

**[各坏四页，为什么换个位置就要多传？](https://zaki-zzz.github.io/LanMend/release-pages.html#zh/windows/0246/ab)** 三份发行包片段，遍历 70 种损坏位置。420 组条件下，源码版精细 CLI 和 zsync 1 KiB 均无需补传文件内容，zsync 4 KiB 在其中 360 组需要补传。[核对区间和元数据开销](checks/RELEASE-PAGES.md#中文)。

**[试算还要传多少](https://zaki-zzz.github.io/LanMend/move/?zh&case=both)** · [下载 Beta 8（Windows / Linux / macOS）](https://github.com/zaki-zzz/LanMend/releases/tag/v0.1.0-beta.8) · [English](README.md)

**[一台电脑实跑四次修复](checks/FINE.md)** · 给受损副本加 131,073 字节文件头，旧版需补传 16 KiB，新版按距文件尾的字节数在本地找齐四页。[查看 36 组对照与失效条件](checks/END.md#中文)。解压精细恢复命令行第二版，用 Python 3.10+ 执行 `python -IB Try.py`，核对落盘文件。

浏览器示例中，两个目录的重叠块只算一次，256 MiB 中已凑齐 **224 MiB**。还差 **32 MiB**，比上限多 1 MiB。把上限调到 32 MiB，看看判断如何变化。演示只做计算，不传文件。

[![合并两处重叠断点复用 224 MiB，并用 31 MiB 上限拦截超额补传](move/preview-zh.png)](https://zaki-zzz.github.io/LanMend/move/?zh&case=both)

[一键自检](#1-在一台电脑上试用-beta-8) · [桌面与命令行指南](checks/SAVE-ELSEWHERE.md) · [在线交互实验](https://zaki-zzz.github.io/LanMend/move/?zh)

[一键复算对照结果](SPEC.md) · Python 3.10+ · `python reproduce.py`

**[两份受损副本能拼成一份完整文件吗？](checks/JOIN.md#中文)** 在 4 MiB 固定样本上，细分命令行模式把互补损坏的正文补传量从 16,384 字节降到 0，仍需传输清单等信息。共同损坏一页时补传 4,096 字节。[三系统对照](checks/JOIN.md#中文)给出 zsync 持平和 rsync 更省的场景。

**[一份副本多出文件头怎么办？](checks/OFFSETS.md#中文)** 37 字节的偏移会让旧版漏掉四个可复用页。新版精细命令行模式用相邻完好块找回它们。在源码目录运行 `python -IB checks/offset_report.py` 核对 24 份 Windows 回执。实际传输可用精细恢复命令行包或从源码构建。

**[相邻分块也变了怎么办？](checks/ANCHORS.md#中文)** 命令行精细模式可按副本分别选择定位参照。两份新增文件的 48 组对照中，12 组正文补传从 16,384 字节降到 0，其余 36 组原已为 0。同页附 37 字节前缀的三系统实测。

**[逐页查看修复过程](https://zaki-zzz.github.io/LanMend/page-gap.html#zh/single/1/ab)** 换一换四个坏页的位置。坏页交错时，命令行精细模式在本地拼齐正文。zsync 用 4 KiB 块时补传 28 KiB，用 1 KiB 块也能拼齐。[查看控制文件开销和 zsync 更省的情况](checks/SHARED-PAGE.md#中文)。

**[另一份副本连一个完整分块都没有怎么办？](checks/SHARED-PAGE.md#中文)** 从第一份副本借一页已验证的内容定位。[首版实测](checks/SHARED-PAGE.md#中文)中，刚超出搜索窗口的六组比 4 KiB zsync 多传了正文。[第二版对照](checks/END.md#中文)的 36 组正文量全部与 zsync 历史记录持平，映射表与协议开销另计。

**[断点里只坏了一个字节](checks/PAGES.md#中文说明)** · 在同一份副本上，命令行细分模式把损坏片段的下载量从 301,300 字节降到 4,096 字节。缺失尾部仍须下载，清单另计。两端均需支持精细恢复的命令行程序。[三系统实测与 rsync 块长对照](checks/REFINEMENT.md#中文说明)。

**[只剩临时文件，任务数据库丢了怎么办？](checks/HANDOFF.md#丢失任务数据库后如何抢救临时文件)** Linux、Windows 和 macOS 从同一份受损副本各找回 33,253,132 字节。运行 `python -I -B checks/handoff_report.py` 离线复算五组结果，也能看到 rsync 少传了多少。

<details>
<summary>恢复实测与适用范围</summary>

[128 MiB 文件，目标盘只剩 132 MiB](checks/COMPACT.md) · 普通模式拼装失败，单文件模式强退后恢复成功。另一次 Windows 10 GiB 测试中，改坏一块后仍复用 511 个完好块。

[截断一块，再核对两端回执](checks/FIELD.md) · 256 MiB 样本的三轮 Windows 回环实测中，仅靠断点需补传 128–132 MiB，加两份指定残片后只需 16 MiB。

[Beta 8 多来源抢救](checks/SALVAGE.md) · 合并断点与多份本地副本，先看还需接收多少字节。

[改一个字节，需要补传多少？](checks/cdc-lab/README.md) 九组重建实测，含 FastCDC 反例。

</details>

## 核心能力

- **原盘满了，换个文件夹接着传**：保留原位置断点不动，指定新盘路径并粘贴新邀请。程序先在本地核验两处已有的 4 MiB 分块，明确算出还差多少数据，设好下载上限确认后才请求文件块（[SAVE-ELSEWHERE.md](checks/SAVE-ELSEWHERE.md)）。
- **发送方已经退出，照样离线补齐**：在 `历史 → 刷新 → 离线补齐` 中合并本机断点与另一份本地残缺/倒序副本，凑齐全部块即通过整份 SHA-256 校验保存（[OFFLINE-FINISH.md](checks/OFFLINE-FINISH.md#zh)）。
- **体积不到原包 1% 的单页离线修复器与百字节差分补片**：可随公开发布包附带一张单文件 HTML 修复页，断网状态下无需知道缺失起点即可补回一处 **≤ 96 KiB** 的连续缺段（[GAP.md](checks/GAP.md#zh)、[RESCUE.md](checks/RESCUE.md#publish)）；或者合用两份各坏几处的 12 MiB 副本，仅靠 **117 字节**补片还原整份原件（[OFFLINE.md](checks/OFFLINE.md)）。

---

## 免安装浏览器交互实验（断网可用）

用一台电脑和示例数据即可在浏览器中试验以下恢复方法。

| 故障场景 | 在线交互实验 | 实测对照与复现方法 |
|---|---|---|
| **未知位置的单处连续缺段（≤ 96 KiB）** | [从文件中间剪掉 98,304 字节 →](https://zaki-zzz.github.io/LanMend/rescue/?zh#gap) | 使用同一份 v1 恢复数据测试 256 组固定删段：旧读取器修复 63 组，新版修复全部 **256 / 256 组**；多剪 1 字节立即停止输出。[GAP.md](checks/GAP.md#zh) · [升级旧修复页](https://zaki-zzz.github.io/LanMend/rescue/?zh#upgrade) |
| **随发行包分发的离线修复页（< 1% 体积）** | [同组坏块与双副本互补 →](https://zaki-zzz.github.io/LanMend/rescue/?zh) | 离线修复 [Beta 6 三平台原包](https://zaki-zzz.github.io/LanMend/rescue/?zh#beta)及[尾部 ≤ 96 KiB 截断](https://zaki-zzz.github.io/LanMend/rescue/?zh#tail)。[用 GitHub Actions 生成修复页](checks/RESCUE.md#publish) |
| **两份损坏副本 → 117 字节补片** | [合用副本 A + B 生成补片 →](https://zaki-zzz.github.io/LanMend/repair/?zh) | 12 MiB 样本单留一份需补 **4,194,421 字节**，合用两份仅需 **117 字节**。[OFFLINE.md](checks/OFFLINE.md) |
| **同一 4 MiB 块内损伤（599 B 对 4 MiB）** | [各错一处 vs. 再加一处同错 →](https://zaki-zzz.github.io/LanMend/repair/?zh&spots) | 两副本错在不同偏移时含清单共传 **599 字节**；存在共同坏点时自动退回整块补传（**4,194,901 字节**）。[SPOTS.md](checks/SPOTS.md) · [反馈样本](https://github.com/zaki-zzz/LanMend/issues/new?template=spots.yml) |
| **跨分区合并断点与流量上限** | [把上限从 31 调到 32 MiB →](https://zaki-zzz.github.io/LanMend/move/?zh&case=both) | 256 MiB 样本本地核验复用 **224 MiB**；两分区各存互补一半时[上限设为 0 MiB 也能完成](https://zaki-zzz.github.io/LanMend/move/?zh&case=full)。[two-places.json](checks/two-places.json) |
| **缓存字节损坏代价模拟** | [1 MiB 缓存改坏 4 字节 →](https://zaki-zzz.github.io/LanMend/?zh#lab) | 同样改坏 32 字节：集中在同一块多收 **4 MiB**，分散在 32 块多收 **128 MiB**。[FOUR.md](checks/FOUR.md) · [SCATTER.md](checks/SCATTER.md) |

---

## 快速上手（桌面端与命令行）

### 1. 在一台电脑上试用 Beta 8

[Windows x64](https://github.com/zaki-zzz/LanMend/releases/download/v0.1.0-beta.8/LanMend-windows-amd64.zip) · [Ubuntu 22.04 x64](https://github.com/zaki-zzz/LanMend/releases/download/v0.1.0-beta.8/LanMend-linux-amd64.tar.gz) · [macOS arm64](https://github.com/zaki-zzz/LanMend/releases/download/v0.1.0-beta.8/LanMend-macos-arm64.tar.gz)

用 [`SHA256SUMS.txt`](https://github.com/zaki-zzz/LanMend/releases/download/v0.1.0-beta.8/SHA256SUMS.txt) 核对压缩包 SHA-256，把整个压缩包解压到新的私有目录。包根目录包含 `START.md`、`Run-local.py`、`BUILD.json` 和 `checks/`。Linux 桌面版需安装 OpenGL 和 `libwayland-client0`。

Windows 程序未签名。macOS 应用没有 Developer ID 签名，也未公证。如果系统拦截启动，请停止试用并保留系统防护。

**三平台一键自检。** 在包根目录打开终端，使用带 SQLite 的 Python 3.10+。主目录所在的本地文件系统需支持硬链接并预留 2 GiB。若没有 `python` 命令，Windows 可改用 `py -3`，Linux 和 macOS 可改用 `python3`。

```sh
python -I -B Run-local.py
```

第一项中断 256 MiB 样本传输，对比仅用断点与额外加入两份本地副本时的补传量。第二项停止单文件接收进程，改动已保存数据中的一位，恢复后核对成品 SHA-256。两项都走本机回环。成功时显示 `PASS 2/2`，回执保存在主目录下新建的 `LanMend-Trials/run-…` 目录。

**无需 Python 的桌面自测。** Windows 打开 `LanMend.exe`，Linux 打开 `lanmend`，macOS 打开 `LanMend.app`。切换到中文，进入 **单机试跑 → 开始单机试跑**，预留 256 MiB 临时空间。程序会中断并恢复另一份 64 MiB 样本，复用量与新接收量之和应为 64 MiB。

### 2. 双机局域网传输与续传

**双机自测。** 在可信私网的两台实体电脑上分别解压 Beta 8。按包内 `START.md` 的双机步骤运行 `field-send` 和 `field-receive`，私下传递邀请，再用 `checks/field_pair.py` 离线核对 `sender.json` 与 `receiver.json`。[测试方案](checks/FIELD.md#局域网双机操作)会提前截断 HTTP 响应，网络保持连接。

[反馈 Beta 8 测试结果](https://github.com/zaki-zzz/LanMend/issues/new?template=recovery8.yml)。五个选择题，无法启动也能反馈。账号和选项将公开，请勿上传邀请或原始回执。

早期版本的桌面操作示例（[双机向导](https://zaki-zzz.github.io/LanMend/trial/?zh) · [发送端步骤](https://zaki-zzz.github.io/LanMend/trial/?zh#sender) · [接收端步骤](https://zaki-zzz.github.io/LanMend/trial/?zh#receiver) · [第五版快测](https://zaki-zzz.github.io/LanMend/trial/?zh&quick) · [换目录实测步骤](https://zaki-zzz.github.io/LanMend/move/?zh&case=clean#walk) · [TESTING.md](TESTING.md)）。

- **发送端**：选定文件（或最大 256 GiB 的文件夹无压缩 ZIP 快照）与本机局域网 IP，开始分享并将私密邀请发给接收方（固定临时 TLS 证书，运行期间最长 1 小时有效）。
- **接收与恢复**：
  - **原路径续传**：`历史 → 刷新 → 恢复`，粘贴新邀请。
  - **换盘/换目录续传**：`历史 → 刷新 → 换位置续传`，合并原断点与新位置已有分块并设好补传上限。
  - **发送方已离线**：`历史 → 刷新 → 离线补齐`，用断点与本地副本直接校验合成（[OFFLINE-FINISH.md](checks/OFFLINE-FINISH.md#zh)）。

---

## 命令行参考与源码构建

需 Go 1.27.5、C 编译器及 Fyne 平台依赖（Ubuntu 22.04 需桌面 OpenGL 与 `libwayland-client0`；macOS 构建见 [`.github/workflows/mac-window.yml`](.github/workflows/mac-window.yml)）：

Beta 8 使用 **LanMend**，`--version` 显示 `LanMend 0.1.0-beta.8`。Beta 7 使用 `Relay`。下表假定 `lanmend` 已加入 PATH。在 Beta 8 解压目录中，Windows 用 `.\LanMend.exe`，Linux 用 `./lanmend`，macOS 用 `./LanMend.app/Contents/MacOS/lanmend`。版本资源和旧命令别名见[桌面构建检查](checks/IDENTITY.md)。

```sh
go build -o lanmend .               # 桌面界面 + 命令行
go build -tags cli -o lanmend-cli . # 仅命令行
go test ./...
```

| 命令 | 用途 |
|---|---|
| `lanmend send INPUT [LOCAL_IP]` / `lanmend send-folder DIR [LOCAL_IP]` | 按 4 MiB 分块计算摘要（或打包目录快照），向标准输出打印私密邀请 |
| `lanmend receive OUTPUT` / `lanmend resume OUTPUT` | 从标准输入读取邀请，仅拉取缺失或损坏块，输出含复用量与新收量的 JSON 收据 |
| `lanmend plan-from OLD NEW` | 核验新旧两处断点并预估仍需补传的数据量 |
| `lanmend resume-from OLD NEW MAX_MiB` | 合并两处断点并按 `MAX_MiB` 硬上限补传 |
| `lanmend resume-updated OUTPUT` | 暂停期间可信发送方更新了源文件时，复用未变动的 4 MiB 分块（[VERSIONS.md](checks/VERSIONS.md)） |
| `lanmend pause OUTPUT` / `lanmend cancel OUTPUT` / `lanmend trial-pause OUTPUT` | 在检查点安全停止并保留已收分块（或让向导样本在 128 MiB 处暂停） |
| `lanmend list` / `lanmend discover` / `lanmend verify FILE` | 查看本地 SQLite 进度记录、发现局域网 mDNS 地址、计算整文件 SHA-256 |
| `lanmend doctor --json [WORKDIR]` / `lanmend benchmark --json [WORKDIR]` | 检查写盘、硬链接与数据库环境，或单机运行 64 MiB 中断恢复基准测试 |

---

## 恢复机制、实测报告与安全边界

- **4 MiB 分块重验与防覆盖发布**：每次恢复都会重新哈希已缓存分块，不盲信中断前留下的状态标签；整份文件 SHA-256 核对通过后以不覆盖硬链接（hard link）发布；组装阶段被强制终止的临时残件会在下次重试同一目标时自动识别回收（[ASSEMBLY.md](checks/ASSEMBLY.md)）。
- **可复现实验记录**：
  - 跨系统强制中断（`Ubuntu ↔ Windows`）：[INTEROP.md](checks/INTEROP.md) · 双容器恢复：[BRIDGE.md](checks/BRIDGE.md) · 跨版本升级：[UPGRADE.md](checks/UPGRADE.md)
  - 路径切换与真实流量计量：[DESTINATIONS.md](checks/DESTINATIONS.md) · 暂停期源文件变更：[CHANGED.md](checks/CHANGED.md) · 与 `rsync` 字节量对照：[BASIS.md](checks/BASIS.md)
- **试用注意事项**：请在双方可信的私网、自己独占的目录中使用非敏感文件副本测试。普通接收预留两份文件的空间，[单文件接收](checks/COMPACT.md)预留一份。元数据和已有断点另占空间。需要换盘或加入本地副本时请选择普通接收。发送文件夹还需在发送端预留临时 ZIP 空间。程序拒绝符号链接和特殊文件。离线修复页包含可推导部分原件内容的恢复数据，保密级别等同原件。

*历史发行包沿用开发名 `Relay`。开发与测试脚本使用 AI 辅助。*
