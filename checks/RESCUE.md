# Give a release its own repair page · 给发行包配一张修复页

[**Cut a stretch anywhere**](https://zaki-zzz.github.io/LanMend/rescue/?en#gap) · [**从任意位置剪掉一段**](https://zaki-zzz.github.io/LanMend/rescue/?zh#gap) · [256 paired cases / 256 组配对实测](GAP.md) · [Upgrade a saved page / 升级旧修复页](https://zaki-zzz.github.io/LanMend/rescue/?zh#upgrade)

[Try it](https://zaki-zzz.github.io/LanMend/rescue/?en) · [中文版](#cn) · [GitHub Actions](#publish) · [Reproduce / 复现](#run)

Save the HTML alongside a download. If the archive later comes up short, open the matching page, pick your damaged copy and click **Check and recover**. The page contains the repair code, block digests and recovery bytes for that exact build. The person with the original can be offline.

**Try the [one-byte experiment](https://zaki-zzz.github.io/LanMend/rescue/?en#tail).** Cut 98,304 bytes from a local sample, save the restored file, then cut 98,305. Both cuts touch seven blocks. In the second case two gaps overlap at one byte and the download button disappears. The sample is generated on your device.

[![Two blocks in one column need help from a second copy](rescue-en.png)](https://zaki-zzz.github.io/LanMend/rescue/?en&case=two)

### Use a page

1. Get the right page for the **exact version and platform** from a trusted publisher. [Beta 6 pages](https://zaki-zzz.github.io/LanMend/rescue/?en#beta) · [Original archives and SHA256SUMS.txt](https://github.com/zaki-zzz/LanMend/releases/tag/v0.1.0-beta.6)
2. Open the saved HTML in a desktop browser with Web Crypto. Paste the archive SHA-256 obtained independently. Pick one or two damaged copies. A single cut can start anywhere. Keep the originals.
3. Save the result to a new file. Select it again in the last field to check what reached disk. If gaps remain, the page lists blocks that another copy could supply. Try a second copy or download the archive again.

**Make a page before you need it.** Pick the complete file in the [local generator](https://zaki-zzz.github.io/LanMend/rescue/?en#make) or use the action below. Keep the HTML separately. It can reveal original data, so give it the same protection as the file. Only open trusted HTML. Anyone who replaces both a page and its embedded checksum can change what it verifies.

<a id="cn"></a>
## 离线修复怎么用

[试试只差一个字节的实验](https://zaki-zzz.github.io/LanMend/rescue/?zh#tail)。先截掉样本末尾的 98,304 字节，恢复后可以另存。再试 98,305 字节，同一位置恰好多缺一个字节，修复页会停止输出。两次都涉及七个块，区别在于两个缺口有没有重叠。

[![连续坏六块，每组各补一块](rescue-zh.png)](https://zaki-zzz.github.io/LanMend/rescue/?zh)

1. 在[第六版修复页列表](https://zaki-zzz.github.io/LanMend/rescue/?zh#beta)选对平台，保存对应 HTML。其他文件请趁原件完好时[制作自己的修复页](https://zaki-zzz.github.io/LanMend/rescue/?zh#make)，与原件分开保管。只有损坏副本时，需要向发布者索取对应修复页或其他数据。
2. 用支持 Web Crypto 的桌面浏览器打开可信的 HTML，按[发布记录](https://github.com/zaki-zzz/LanMend/releases/tag/v0.1.0-beta.6)另行核对压缩包的 SHA-256。选一份受损副本，单处缺段可位于任意位置，点「检查并尝试恢复」。同组有冲突时可再加一份受损副本。
3. 整份校验通过后另存新文件。页面底部可以重新选择磁盘上的结果复核。修复页含可还原部分原文的数据，按原件的保密等级存放。内置校验值只能验证与该页的一致性，请独立确认来源。

<a id="publish"></a>
## GitHub Actions

After building the final archive on an Ubuntu runner, add these steps to your job. Supply an optional lowercase `sha256` input to check the build against a known digest. The action creates a new HTML file in an existing folder. Attach it alongside the archive using your normal release step.

在 Ubuntu 构建任务产出最终压缩包后加入以下步骤。可选输入 `sha256` 接受小写的 64 位十六进制校验值。输出目录须已存在，文件名须是新的。这个步骤只在运行器上写文件，发布时把 HTML 加入原有附件清单即可。

```yaml
- uses: actions/setup-python@v6
  with:
    python-version: '3.12'
- uses: zaki-zzz/LanMend/.github/actions/recovery@cfa47af68ad4cfdce7b5f729897bdf3290e7ad4c
  with:
    file: dist/app.zip
    output: dist/app-repair.html
```

Local CLI from a checkout, using only the Python standard library · 本地命令只用 Python 标准库

```sh
python -B rescue/pack.py dist/app.zip dist/app-repair.html
```

### Why the last byte matters · 为什么一个字节会影响结果

Split the file into 16 KiB blocks. For block number *i*, use group *i* modulo 6. Each group gets one XOR block. A short final block contributes zeros beyond its end only during XOR. First reuse blocks that match SHA-256 in either copy.

For the Windows archive, a clean cut of 96 KiB leaves **2,199 bytes** of block 1444. The last block, 1450, is also 2,199 bytes long. Once the other blocks in that group have been removed from parity, the first 2,199 bytes hold the XOR of those two pieces. The saved prefix recovers the last piece. The rest of the parity directly supplies the missing end of block 1444. Both block digests and the full digest must match.

按 16 KiB 切块，编号从零开始，轮流分到六组。每组存一个异或恢复块，短尾块只在参与异或时补零。先从两份副本里复用逐块校验通过的数据。Windows 包截短 96 KiB 后，第 1444 块还剩 2,199 字节，恰好覆盖同组末块 1450 的全部长度。扣掉其他已知块后，用这段残留数据还原末块，剩余位置直接补回第 1444 块的后半段。两块分别通过 SHA-256 校验，整份文件还要再验一次。

| Beta 6 archive / 原包 | Original bytes / 原件 | HTML bytes / 修复页 | Ratio / 比例 | Shared group / 同组块号 | Overlap / 重叠字节 |
|---|---:|---:|---:|---|---:|
| Windows x64 | 23,758,999 | 218,332 | 0.919% | 1444, 1450 | 2,199 |
| macOS arm64 | 23,667,132 | 218,076 | 0.921% | 1438, 1444 | 8,636 |
| Linux x64 | 23,748,966 | 218,288 | 0.919% | 1443, 1449 | 8,550 |

HTML size includes the interface, hashes, encoding and 98,304 recovery bytes. These percentages apply to these builds. Small files have proportionally higher overhead. The supported range is 1–256 MiB. The browser needs memory for the output and temporary copies. The updated page handles one continuous deletion up to 96 KiB with the rest intact. Insertions, multiple cuts or other damage in the same group may require another copy.

表中大小包含界面、校验值、编码和 98,304 字节恢复数据。占比只针对本次三个包，小文件占比更高。支持 1 至 256 MiB，浏览器须有足够内存保存输出和临时副本。新版可补回不超过 96 KiB 的单处连续缺段，前提是其余数据完好。插入、多处删除或同组的其他损坏可能仍需另一份副本。

### Related tools · 相关工具

[PAR2](https://github.com/Parchive/par2cmdline) provides configurable archive redundancy. [par2deep](https://github.com/brenthuisman/par2deep) manages PAR2 files recursively. [Compute checksums](https://github.com/marketplace/actions/compute-checksums) generates digests in CI. LanMend packages a fixed recovery budget, matching digests and a bilingual reader into one file for people who may have neither an installed repair utility nor a connection to the publisher.

PAR2 提供可配置的恢复冗余，par2deep 可递归管理校验文件，Compute checksums 在构建时生成摘要。LanMend 关注收件人断网后的操作，把匹配的恢复数据、校验清单和中英双语工具一起装进一个 HTML。需要更灵活的冗余量或大规模归档时，可优先考虑 PAR2。

<a id="run"></a>
### Reproduce · 复现

Python 3.12, Node 22, Chromium. Run at the repository root. For the last two commands put all three original Beta 6 archives and their unmodified `SHA256SUMS.txt` in `release/`. No archive is extracted or executed. The 256 MiB case needs at least 1 GiB free temporary space.

在仓库根目录执行。最后两条需要把第六版发布的三个原包和原始校验清单放在 `release/` 中。全程直接读压缩包字节，无需解压或运行。上限测试需至少 1 GiB 临时空间。

```sh
python -B rescue/build.py --check
python -B checks/test_rescue_pack.py
node checks/rescue-core.cjs
node checks/rescue-gap.cjs
node checks/rescue-matrix.cjs
npm install --ignore-scripts --no-save --no-package-lock playwright-core@1.66.1
npx --no-install playwright-core install chromium
node checks/rescue-browser.cjs
node checks/rescue-limit.cjs
python -B rescue/build.py --check --archives release
node checks/rescue-browser.cjs --archives release
```

[Run the workflow](https://github.com/zaki-zzz/LanMend/actions/workflows/recovery.yml) manually to test the pinned action and all three published downloads. On pushes the suite uses synthetic files and verifies the embedded release records. The browser test disables networking, reloads downloaded results and compares their bytes with the inputs.

| Test on the three archives / 三个原包的测试 | Expected result / 结果 |
|---|---|
| Cut 98,304 bytes at offset 280,727 / 从偏移 280,727 处剪去 98,304 字节 | Original restored and reopened / 恢复并回读一致 |
| Cut 98,305 bytes there / 同处多剪一字节 | No download / 停止输出 |
| Remove last 81,921 or 98,304 bytes / 末尾截短 | Original restored and reopened / 恢复并回读一致 |
| Remove last 98,305 bytes / 末尾多截一字节 | No download / 停止输出 |
| Damage blocks 0 and 6 in A / A 同组两块损坏 | No download / 停止输出 |
| Add B with only block 6 damaged / 加入仅第 6 块损坏的 B | Borrow block 0 and reconstruct 6 / 复用 0 并恢复 6 |
| Enter a mismatched publisher digest / 输入错误校验值 | No download / 停止输出 |

These are browser tests on original release files. The three archive names identify target builds. They do not count as three native OS installations or independent user reports.

手动触发工作流还会从 GitHub 下载三个原包，并按接入示例运行固定版本的 Action。自动测试禁用浏览器网络，保存、重新读取并比对恢复文件。这里测的是三个平台的原始发布包，安装测试与外部用户反馈另行记录。
