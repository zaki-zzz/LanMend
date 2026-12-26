# Repair a file offline · 离线补片

[Run the sample](https://zaki-zzz.github.io/LanMend/repair/?en) · [中文试用](https://zaki-zzz.github.io/LanMend/repair/?zh) · [Single HTML file / 离线单文件](../repair/index.html) · [Reference data / 对照数据](repair-reference.json)

[Same 4 MiB block damaged twice? / 两份副本坏了同一块？](SPOTS.md) · [2 bytes](https://zaki-zzz.github.io/LanMend/repair/?en&spots) · [再加一处同错](https://zaki-zzz.github.io/LanMend/repair/?zh&shared)

## Try the sample

Choose **Only A**, then **Use A + B**. The patch drops from 4,194,421 to **117 bytes**. Choose **Make patch and verify**. The browser generates the missing bytes from a synthetic original, reconstructs the file and checks its SHA-256. Download the result and select it again to check the saved copy.

[![The sample shows which copy supplied each block and the 117 bytes still missing.](repair-en.png)](https://zaki-zzz.github.io/LanMend/repair/?en)

### With your own files

1. Both people open the page and choose **Save offline**. Open the saved HTML in a browser with Web Crypto. You can disconnect before selecting any files.
2. [Original holder](https://zaki-zzz.github.io/LanMend/repair/?en&source) · Pick the complete original, create and save its JSON manifest. Send it privately to the recipient. A manifest prepared before damage works too.
3. [Recipient](https://zaki-zzz.github.io/LanMend/repair/?en&receiver) · Select that trusted manifest and one or two ordinary copies. Check them. If all blocks are available, assemble locally. Otherwise, save the missing-block request and return it to the original holder.
4. **Original holder** · Select the original and the request. Review the number of bytes and block indices. Verify the original, build the patch and save it. Send only to someone entitled to the entire file.
5. **Recipient** · Select the patch with the same copies. Recheck or reopen the files if you left the page. Assemble, save under a fresh name, then select the download again to verify the saved bytes. Keep your input copies.

A raw patch is unencrypted and can contain the whole file. The manifest and request include identifying file hashes. Use trusted private channels. The page never submits these files. A matching hash establishes agreement with the chosen manifest. Get the manifest from a trusted source.

## 试用样本

先选「只留 A」，再选「合用 A + B」。需要的补片从 4,194,421 字节降到 **117 字节**。点「生成补片并验证恢复」，浏览器会从合成原件切出缺块，拼好文件并核对整份 SHA-256。另存后可以重新选回下载的文件，检查实际保存的内容。

[![两份副本合用后只缺最后 117 字节](repair-zh.png)](https://zaki-zzz.github.io/LanMend/repair/?zh)

### 用自己的文件

1. 两边先打开网页，点「保存离线网页」。用支持 Web Crypto 的浏览器打开保存的 HTML，可以先断网再选文件。
2. [原件方](https://zaki-zzz.github.io/LanMend/repair/?zh&source)选择完好原件，生成校验清单。将 JSON 清单私下交给修复方。文件损坏前保存的清单也能用。
3. [修复方](https://zaki-zzz.github.io/LanMend/repair/?zh&receiver)选中可信清单和一到两份普通副本，点「核验副本」。已有全部分块就直接合并。还有缺块则另存请求，交给原件方。
4. 原件方选中原件和请求，检查字节数与块号，核验原件并制作补片，保存后交给有权取得整份文件的人。
5. 修复方保留同样的副本，选中补片。如果已经关掉页面，重新选择清单和副本并核验。合并并校验后另存为新文件，再选回下载文件检查。保留输入副本。

补片是原始明文，有时会包含整份文件。清单和请求含文件指纹，请通过可信的私密渠道交换。页面不会提交所选文件。校验只能确认与所选清单一致，清单来源需要可信。

## Measurements · 实测

| Available / 可用副本 | Missing indices / 缺块编号 | Raw patch / 补片字节 |
|---|---|---:|
| A | 0, 3 | 4,194,421 |
| B | 2, 3 | 4,194,421 |
| A + B | 3 | 117 |

The 12,583,029-byte sample uses 4,194,304-byte blocks and a 117-byte tail. At zero-based offset i, the byte value is `((i % 251) * 17 + floor(i / 4194304) * 41 + 11) % 256`. Flip bit 0 at offsets 0 and size − 1 in A, and 8,388,608 and size − 2 in B. This makes different full blocks and the same short tail fail verification. The example measures **raw patch bytes only**. It excludes the JSON manifest, request and any transport overhead.

样本共 12,583,029 字节。按上式从 0 号字节生成，在 A 的首字节和倒数第一字节、B 的第 8,388,608 号字节和倒数第二字节分别翻转最低位。两份各坏了不同的整块，尾块共同损坏。表中只统计补片内容，清单、请求和传递过程另有开销。

- [Browser test / 浏览器测试](repair-browser.cjs) · Two offline Chromium contexts exchange downloaded bytes, reject bad patches, invalidate old results after input changes and recheck the saved copy. Both contexts run on one host. 两个独立离线会话位于同一台电脑，实测交换下载内容、拒绝坏补片、切换文件后清空旧结果和重新校验下载。
- [Desktop comparison / 桌面清单对照](bridge_repair.py) · A Windows x64 Beta 6 sender on loopback returned the same manifest as Python and the JS core. Devin separately reported the same four hashes from the Ubuntu 22.04.5 x64 Beta 6 sender using an independent Python implementation. Windows 实测和 Devin 报告的 Ubuntu 结果一致。两端各自连接本机发送端。
- [Core regression tests / 核心回归](repair-core.cjs) · Includes 16 block-availability combinations, repeated blocks, short tails, invalid requests, changed inputs and wrong final hashes. 覆盖 16 种分块可用组合、重复块、末块、错误请求、输入变化和整份校验失败。

### At the 256 MiB limit · 256 MiB 上限实测

We saved the deployed HTML from the public page and opened it offline in two Edge contexts on Windows. The original was 64 blocks filled with the byte values 1 through 64. The second file had the first 63 blocks. The recipient requested only block 63. Both the independently hashed download and the file selected again in the page matched the source.

从公开网页保存单文件 HTML，在同一台 Windows 电脑上用两个 Edge 离线会话测试。64 个块依次填入字节值 1 至 64，副本只保留前 63 块。修复方只请求了第 63 号块。下载后独立核对散列值，再在网页里选回文件核验，均与原件一致。

| Manifest / 清单 | Request / 请求 | Patch / 补片 | Verified output / 校验通过的成品 |
|---:|---:|---:|---:|
| 4,390 B | 106 B | 4,194,304 B | 268,435,456 B |

[Reproduction / 复现脚本](repair-limit.cjs) · SHA-256 `fea6c309deb0365fd3aa33cf0aca06370e2382eae663ef617bf64216750d1633`

### Reproduce · 复现

From the repository root, use Python 3.12+, Node 22+ and an extracted [Beta 6 executable](https://github.com/zaki-zzz/LanMend/releases/tag/v0.1.0-beta.6). The last two install commands prepare the browser test. 在仓库根目录运行，用解压后的可执行文件替换路径。浏览器测试需先安装依赖。

~~~sh
python repair/build.py --check
node checks/repair-core.cjs
python checks/bridge_repair.py PATH_TO_BETA6
npm install --ignore-scripts --no-save --no-package-lock playwright-core@1.66.1
npx --no-install playwright-core install chromium
node checks/repair-browser.cjs
node checks/repair-limit.cjs
~~~

The final check needs at least 1 GiB free in temporary storage and spare memory. 最后一项需预留至少 1 GiB 临时空间和充足内存。

### Compatibility and boundaries · 适用范围

- The desktop sender and page share `{Size,Sum,Blocks}`. Use the page to create a manifest. No desktop invitation is needed or accepted. The page reads ordinary copies at fixed offsets. Desktop checkpoint directories and shifted blocks require a different workflow. 桌面发送端与网页的清单字段相同。用网页生成清单，无需邀请。输入为普通文件，按固定位置核对，不直接读取桌面断点目录，无法自动对齐移位数据。
- Request JSON contains `{Size,Sum,Indices}`, with strictly increasing zero-based indices. Concatenate those original blocks in order, with the exact last length and no header. The recipient verifies the blocks and full file before offering a save. 请求以递增的块号列出缺口。按序拼接所需原始块，保留末块实际长度，无额外头部。分块和整份校验通过后才提供下载。
- Files from 1 byte through 256 MiB. Whole-file verification needs memory for multiple buffers. Keep spare memory, especially on mobile. If all copies lack a block, a source for its bytes is still needed. 普通文件限 1 字节到 256 MiB。整份校验需要多个缓冲区，手机尤其要注意内存。两份都缺的块仍需从完好来源取得。

### Related projects · 已有项目

[torram](https://github.com/vbuell/torram) merges partial torrent downloads. [bt-patch](https://github.com/ltxhhz/bt-patch) repairs files using known positions or zero-filled holes. [par2cmdline](https://github.com/Parchive/par2cmdline) can use extra files and recovery data. Here the user can see the cost of losing each copy and exchange just a manifest, a missing list and the requested data, using one offline HTML file.

torram 合并种子下载的残缺文件，bt-patch 支持按位置或零字节空洞修补，par2cmdline 能利用额外文件和恢复数据。LanMend 在同一份离线网页里展示每个副本单独贡献的数据量，并支持用清单、缺块请求和补片完成交接。
