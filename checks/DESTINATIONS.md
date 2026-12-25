# Same file, different folder · 同名文件换个文件夹，还能续传吗？

**Use History to reopen the original destination.** A 256 MiB sample paused halfway. The same name in an empty second folder took another 256 MiB. Going back to the original folder and name saved 128 MiB, even after both detours. All finished files had the same SHA-256.

**在历史里核对原文件夹和文件名。** 256 MiB 的样本传了一半，换到空文件夹，保留原名也要再传 256 MiB。换目录和改名各试一次再回到原路径，仍能省下 128 MiB。成品的 SHA-256 全部相同。

[Try it / 双机快测](https://zaki-zzz.github.io/LanMend/trial/?zh&quick#receiver) · [Beta 5](https://github.com/zaki-zzz/LanMend/releases/tag/v0.1.0-beta.5) · [Hosted runs / 云端记录](https://github.com/zaki-zzz/LanMend/actions/runs/51861022378) · [Raw bytes / 字节明细](destinations.json)

| Destination / 接收目标 | Reused / 复用 MiB | Received / 新收 MiB | What the guide can tell / 网页判断 |
| --- | ---: | ---: | --- |
| B, same name / 换文件夹，原名 | 0 | 256 | Name and bytes match. The counts flag a full transfer. / 名称、内容都符合，计数显示全量重传 |
| A, new name / 原目录，改名 | 0 | 256 | Filename mismatch / 文件名不符 |
| A, original name / 回原目录及原名 | 128 | 128 | Expected split / 符合预期 |
| New paused copy, one byte flipped / 独立断点，改坏一个字节 | 124 | 132 | Other counts / 其他数量 |

## Independent measurement · 独立计量

The table below gives **MiB forwarded from sender to receiver** by a loopback byte counter outside both processes. This includes TLS and HTTP overhead. It excludes reverse traffic, TCP/IP headers and packet retransmissions. Reverse counts are in the JSON. Values are rounded to three decimals.

下表是两端进程之外的本机计量程序实际向接收端转发的 **MiB**，包含 TLS 和 HTTP 开销，保留三位小数。反向流量单列在 JSON 中。这里没有计算 TCP/IP 包头或网络层面的重传。

| Environment / 环境 | B | Rename / 改名 | Original / 原路径 | Repair / 修复 |
| --- | ---: | ---: | ---: | ---: |
| Windows · Edge · local / 本机 | 256.395 | 256.382 | 128.199 | 132.196 |
| Ubuntu · Chromium · CI | 256.385 | 256.384 | 128.196 | 132.198 |
| Windows · Chromium · CI | 256.364 | 256.363 | 128.182 | 132.189 |
| macOS arm64 · Chromium · CI | 256.385 | 256.384 | 128.196 | 132.211 |

Across these four runs the original path took **128.182–128.199 MiB** downstream. Repair took **132.189–132.211 MiB**. [The earlier three-system test](https://github.com/zaki-zzz/LanMend/actions/runs/51860757723) ran the same two detours and return without the counter.

四组实测中，原路径续传下行 **128.182–128.199 MiB**，单块修复下行 **132.189–132.211 MiB**。[上一轮三系统测试](https://github.com/zaki-zzz/LanMend/actions/runs/51860757723)直接连接两端，也测了换目录、改名和回到原路径。

## How to repeat it · 如何复测

1. Two browser contexts open the English sender and Chinese receiver guides. The sender generates the sample. The receiver supplies a random basename. The driver pins the archive hash and starts a fresh pair of CLI processes for each attempt on the same host.
2. Pause using a relative path, check the absolute history entry and hash all 32 saved blocks. Finish the two alternate paths. Check that each saved block survived and that the paused destination is still absent. Resume by absolute path and verify three distinct output files.
3. Leave the three complete copies in place. Pause at a fresh destination, flip one byte at offset 4096 in saved block 7 and resume. One extra 4 MiB block crosses the connection. For each of six transfers the forward count must exceed the expected file payload by less than 1 MiB.
4. Pass the completed files and receipt counts back to the guide. The browser cannot read the parent directory. The test simulates the final checkbox to check its labels. No feedback is submitted. These are automated loopback runs. A person doing the [two-computer trial](https://zaki-zzz.github.io/LanMend/trial/?en&quick) confirms the desktop steps separately.

1. 英文发送页和中文接收页各用一个独立浏览器环境。发送页生成样本，接收页指定随机文件名。脚本校验发布包摘要，每次都在同一台机器启动一对新的命令行进程。
2. 用相对路径暂停，核对历史里的绝对路径，记录 32 块的摘要。分别换目录和改名接收，确认原有各块完好、原路径还没有成品。最后用绝对路径续传，确认三个成品是相互独立的文件。
3. 保留三个成品，另开一个路径暂停，把编号 7 的分块在偏移 4096 处改坏一个字节，再续传。实测多传了一个 4 MiB 分块。六次传输分别要求下行计量值高于预期文件数据量，差额小于 1 MiB。
4. 把成品和收据交回网页。浏览器看不到上级目录。脚本模拟勾选，只检查页面分类，不提交反馈。真人双机试用时，需要参与者本人确认桌面操作。

Run from a clean checkout with Node 22, Python 3.13 available as `python`, and at least 2 GiB free in the temporary directory. On Linux install Chromium's required libraries first. See the [workflow](../.github/workflows/destinations.yml).

在干净的仓库目录运行，使用 Node 22 和 Python 3.13（命令名为 `python`），临时目录至少留出 2 GiB。Linux 请先装好 Chromium 所需的系统库，见[工作流](../.github/workflows/destinations.yml)。

```sh
npm install --ignore-scripts --no-save --no-package-lock playwright-core@1.66.1
npx --no-install playwright-core install chromium
node checks/destinations.cjs
```

[Syncthing’s DownloadProgress](https://docs.syncthing.net/events/downloadprogress.html) already separates temporary-file reuse, copies from other sources and downloads. This test pairs destination changes with an independent byte count on one release. It measures no competing product.

[Syncthing 的进度事件](https://docs.syncthing.net/events/downloadprogress.html)已有临时分块复用、其他来源复制和下载的分类。这里检验的是同一发布包换路径后，复用计数与独立测量是否吻合。实验未比较其他软件的性能。
