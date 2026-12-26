# One missing stretch · 文件中间少了一段怎么办

[中文实测](#zh) · [Try in English](https://zaki-zzz.github.io/LanMend/rescue/?en#gap) · [打开中文演示](https://zaki-zzz.github.io/LanMend/rescue/?zh#gap) · [Report sample results / 反馈样本结果](https://github.com/zaki-zzz/LanMend/issues/new?template=gap.yml)

[![The demo reconstructs seven blocks after a cut through the middle](gap-en.png)](https://zaki-zzz.github.io/LanMend/rescue/?en#gap)

Remove **98,304 bytes**, save the verified result, then try **98,305 bytes**. With that extra byte missing, the sample has no verified output to save. Move the slider to try other positions. The reader gets only the shorter file and the recovery record made before the cut.

For your own files, [make a matching page](RESCUE.md) while the original is available. Already saved one? [Upgrade a v1 page](https://zaki-zzz.github.io/LanMend/rescue/?en#upgrade) by selecting the old HTML as data. The upgrade reuses the digests and parity without running the old HTML or needing the original archive. Check the expected digest independently.

### Why seven blocks can fit in six

A missing stretch moves every later byte to the left. The reader tries each unmatched block again, shifted by the size deficit. Only blocks that pass their own digest check count. Six 16 KiB recovery blocks can cover a cut of up to 96 KiB. An unaligned cut can touch **seven** blocks. The two ends share a recovery block.

XOR out the known blocks in the shared group. What remains is the XOR of the two ends. Try a split between the intact prefix and the realigned suffix. For a single cut of up to 96 KiB each byte position has at least one known side. A short final block contributes zero past its end. Both reconstructed blocks must match their digests. The final file must match the full SHA-256 before the reader offers to save it.

<a id="zh"></a>
### 中文实测

[![在样本中间剪去一段，再恢复七个分块](gap-zh.png)](https://zaki-zzz.github.io/LanMend/rescue/?zh#gap)

拖动滑块选位置，先剪掉 **98,304 字节**，保存校验通过的样本。再多剪 **1 字节**，这个样本就无法完整恢复，保存按钮会消失。恢复程序只拿到缩短的副本和预先生成的恢复记录，剪切位置由它自己判断。

处理自己的文件时，请在原件还完好时[制作配套修复页](RESCUE.md)。已有 v1 修复页，可以[读取旧页并另存新版](https://zaki-zzz.github.io/LanMend/rescue/?zh#upgrade)。升级只读取旧页里的数据，不执行旧页面代码，也无需重新找回原件。请从独立可信的来源核对原件摘要。

中间少了一段，后面的字节都会左移。程序根据文件短了多少，从末尾重新对齐，逐块核验。六组恢复数据每组 16 KiB，合计 96 KiB。剪切位置偏离分块边界时，一次可能伤到**七块**，第一块和第七块恰好在同一组。

扣掉这一组其余完好的块，剩下两端的异或结果。尝试不同的分界位置，左边用前一块留下的开头，右边用后一块对齐后的末尾。缺段不超过 96 KiB 时，每个字节位置至少有一端已知，短尾块以外按零处理。两端分块和整份文件都要通过校验才能保存。

### Same records, same cuts · 相同恢复记录，相同剪切位置

[Prior reader / 旧版](https://github.com/zaki-zzz/LanMend/commit/cd2da10f0497e1d0b4a1a5498450751e2614bd06) · [New reader / 新版](https://github.com/zaki-zzz/LanMend/commit/cfa47af68ad4cfdce7b5f729897bdf3290e7ad4c) · [Cases / 测试脚本](rescue-matrix.cjs)

| Cut position / 缺段位置 | Cases / 例数 | Prior / 旧版 | New / 新版 |
|---|---:|---:|---:|
| Ends at EOF / 恰好剪到末尾 | 32 | 32 | 32 |
| Leaves one byte / 末尾仅余一个字节 | 32 | 31 | 32 |
| Other starts, including byte zero / 其他位置，含文件开头 | 192 | 0 | 192 |
| **Exact matches / 逐字节一致** | **256** | **63** | **256** |

Eight synthetic files, 32 lengths from 1 to 98,304 bytes per file, seed `0x5eedc0de`. The fixtures include repeated, sparse and pseudorandom data. Each recovered file is compared byte for byte. The script also verifies identical v1 records from both encoders. In 12 additional over-budget cases and 12 cases with two cuts the new reader returned no file. These fixed tests do not estimate real-world success rates.

八份合成文件，每份剪 32 种长度，含重复、稀疏和伪随机数据。脚本校验两版生成的恢复记录完全相同，再将每次恢复结果与原件逐字节比对。另测 12 例超限和 12 例双缺段，均未输出文件。这组固定样本不能用来估算用户实际成功率。

### Published archives, browser offline · 浏览器离线实测发布包

[Beta 6 originals / 原包](https://github.com/zaki-zzz/LanMend/releases/tag/v0.1.0-beta.6) · [Browser assertions / 浏览器测试](rescue-browser.cjs) · [Run in GitHub Actions / 云端复现](https://github.com/zaki-zzz/LanMend/actions/workflows/recovery.yml)

At byte **280,727** (zero-based), delete 98,304 bytes. Save the output, read it back and compare with the original. Repeat at the same position with one extra byte removed. All three older Beta 6 pages also upgraded to byte-identical copies of the new pages.

从偏移 **280,727**（从零开始）剪去 98,304 字节，保存后回读比对，再在同一位置多剪一个字节。三个旧版修复页升级后的文件也与新版逐字节一致。这里测的是浏览器处理三个平台的发布包，桌面系统安装和用户反馈另行统计。

| Archive / 发布包 | HTML bytes / 修复页字节 | Realigned intact bytes / 重新对齐的完好字节 | 98,304 | 98,305 |
|---|---:|---:|---|---|
| Windows x64 | 218,332 | 23,365,783 | Exact / 一致 | No save / 不可保存 |
| macOS arm64 | 218,076 | 23,273,916 | Exact / 一致 | No save / 不可保存 |
| Linux x64 | 218,288 | 23,355,750 | Exact / 一致 | No save / 不可保存 |

### Reproduce · 复现

Run at the repository root with history, Node 22+ and Python 3.12+. See [full offline browser instructions](RESCUE.md#run).

在保留提交历史的仓库根目录执行。Python 将旧版读取器写入临时目录。浏览器测试及三个原包的准备步骤见[完整复现指南](RESCUE.md#run)。

```sh
node checks/rescue-gap.cjs
python -c "import pathlib,subprocess,tempfile; d=tempfile.TemporaryDirectory(); p=pathlib.Path(d.name)/'prior.cjs'; p.write_bytes(subprocess.check_output(['git','show','cd2da10f0497e1d0b4a1a5498450751e2614bd06:rescue/core.js'])); subprocess.run(['node','checks/rescue-matrix.cjs',str(p)],check=True); d.cleanup()"
```

### Related work and scope · 已有方案与适用范围

[PAR2](https://github.com/Parchive/par2cmdline) and [par2rs](https://github.com/mjc/par2rs) cover archive recovery and locating displaced data. See also [MultiPar 使用讨论](https://meta.appinn.net/t/topic/39807). The constraint here is compatibility with already distributed LanMend pages. Existing users can gain middle-cut recovery without repacking a release or adding any recovery bytes.

PAR2 系列已有文件修复与错位查找方案。这里解决的是如何沿用用户手里的 LanMend v1 修复记录。只替换读取逻辑，原有恢复数据仍为 96 KiB，发行包无需重打。适用范围为 1 至 256 MiB，单处连续缺段且其余数据完好。插入、多处缺段或其他损坏可能需要第二份副本。

For files from 1 to 256 MiB with a single contiguous cut and otherwise intact data. Insertions, multiple cuts or additional corruption can require another copy.
