# Same block, two different repairs · 同一块，两种补片

[Try the sample](https://zaki-zzz.github.io/LanMend/repair/?en&spots) · [中文试用](https://zaki-zzz.github.io/LanMend/repair/?zh&spots) · [中文页面截图](spots-zh.png) · [Raw results / 原始数据](repair-spots.json) · [Report your result / 自愿反馈](https://github.com/zaki-zzz/LanMend/issues/new?template=spots.yml)

**The two copies disagree in exactly two places in both examples.** In one case, a two-byte patch repairs the file. In the other, both copies also contain the same wrong byte. Only the original holder can check that the bytes we intend to keep are correct in this workflow.

**两组样本中，两份副本都只有两个位置不一样。** 第一组补两个字节就能恢复。第二组在第三个位置还错成了同一个值。原件方核对其余内容后才知道能不能发小补片。

[![Two differences in block 01. The two-byte patch brings the three files to 599 bytes.](spots-en.png)](https://zaki-zzz.github.io/LanMend/repair/?en&spots)

| Case / 方案 | Manifest / 清单 | Request / 请求 | Patch / 补片 | Total bytes / 合计字节 | Saved / 节省 |
|---|---:|---:|---:|---:|---:|
| Whole block / 整块基线 | 369 | 104 | 4,194,304 | 4,194,777 | 0 |
| [Separate errors / 各错一处](https://zaki-zzz.github.io/LanMend/repair/?zh&spots) | 369 | 228 | 2 | 599 | 4,194,178 |
| [Shared error / 再加一处同错](https://zaki-zzz.github.io/LanMend/repair/?zh&shared) | 369 | 228 | 4,194,304 | 4,194,901 | −124 |

These are file lengths from a controlled browser handoff. They include both compact JSON files and the raw patch. Transport, the web page, the original and the two local copies are outside the count. The shared error costs 124 extra bytes because the longer request already went out. The two cases illustrate a decision, not a typical savings rate.

表中统计交换的三个文件的实际长度，不计网页、传输协议和双方已有的文件。共同损伤时差异请求已经发出，最终多花了 124 字节。这两个案例用于展示选择依据，节省比例不能外推到日常文件。

## Try your files · 使用自己的文件

1. Open the [offline repair guide](OFFLINE.md) and save the page on both sides. Choose an original and create the manifest. Keep the copies unchanged throughout the exchange.
2. Choose **I have damaged copies**, the trusted manifest and two copies. Check them. When **Try a smaller patch** appears, compare the two possible totals. Select it before saving the request to opt in. The original whole-block request remains available.
3. The original holder reviews the request. Check the actual byte count on the build button. If the retained data disagree, this button offers all missing blocks. No patch downloads automatically.
4. Load the patch on the recipient side with the original inputs. The viewer checks every block and the complete file. Save under a new name, then select the saved file to check it again.

1. 两端按[离线补片指南](OFFLINE.md)保存网页。原件方生成清单，私下交给修复方。使用过程中保留副本原样。
2. 点「我有损坏副本」，选择可信清单和两份副本，核验后如有「试算差异补片」可点击查看两种可能的合计。试算后再保存请求便采用差异方案。随时可改用整块请求。
3. 原件方查看请求，核对按钮上的实际大小。保留内容与原件不符时，按钮会显示全部缺块的字节数。确认制作后可手动保存补片。
4. 修复方使用同样的副本和清单载入补片。逐块和整份校验通过后另存，再把下载文件选回页面复核。

**Private handoff / 私下传递** · The request reveals offsets and fingerprints of retained data. The patch contains original bytes and can include the full file. Share privately only with trusted people entitled to that data. Never attach these files to a public report. The report link opens a voluntary GitHub form with fixed choices.

请求会透露差异位置和保留内容的指纹。补片含原始明文，最多可能包含整份文件。只在可信、获准持有该文件的人之间私下交换。反馈表是公开的，只选选项，不要上传文件、清单或请求。

## What goes on the wire · 交换格式

The ordinary request still carries `Size`, `Sum` and ascending missing `Indices`. Optional `Spots` entries carry a zero-based `Block`, sorted non-overlapping `Runs` of [offset within block, length] and `Kept`, the SHA-256 of one copy of that block with all runs zeroed. The donor checks the entire original and the same masked blocks. If any check of retained bytes fails, the quote reverts to **all** missing blocks. An original with the wrong full hash is rejected outright.

The raw patch concatenates requested bytes in ascending block and run order. A block without a selected range travels whole. Compact patches are strictly shorter, so the recipient recognizes the ordinary format by length, otherwise derives the ranges from the two copies again. Length only chooses the layout. The trusted manifest determines whether any result can be saved. Old senders can still supply full blocks.

普通请求保留大小、完整指纹和递增的缺块编号。可选的 `Spots` 按块编号排列。每项含块号、块内的差异区间和把这些区间清零后的整块指纹。偏移从零起算。原件方先确认整份原件，再作同样的清零比较。任一保留区不一致，整次改按所有缺块计费。原件本身不符则拒绝制作。

补片按块号和块内偏移升序直接拼接。未选择差异区间的缺块仍按整块传。差异补片严格短于原方案。接收端根据长度识别整块格式，遇较短的补片则用两份副本重新确定位置。两种格式均须符合清单。旧发送页仍可返回整块。

Limits · 1 byte–256 MiB, 4 MiB blocks, up to 512 runs per request and 16 KiB per JSON file. Only complete pairs of aligned blocks qualify. The selector prefers blocks with higher estimated net savings and uses the shorter request when the extra metadata would erase the savings. A greedy choice need not be optimal. Insertions, shifts and dense differences may require whole blocks.

限制 · 1 字节至 256 MiB，固定 4 MiB 分块。每份请求最多 512 个区间，每个 JSON 文件最多 16 KiB。只有两份都存在的完整对齐块能比较差异。优先选择预计净节省较大的块，元数据抵消收益时用整块请求。这是贪心选择。插入、移位或密集差异可能需要整块补回。

## Reproduce · 复算

Use the [same original as the short-tail test](OFFLINE.md), 12,583,029 bytes. In block 1, flip the low bit at offset 17 in A and 4,194,281 in B. For the second case also flip the low bit at offset 444 in both. All offsets refer to that block. See [independent Python reference](repair-spots.py), [core cases](repair-spots.cjs) and [two offline contexts](repair-browser.cjs).

与短尾样本共用 12,583,029 字节的原件。在第 1 块内，A 的 17 号字节和 B 的 4,194,281 号字节各翻转最低位。第二组在两份副本的 444 号字节再做同样操作。从仓库根目录用 Python 3、Node 22 和 Playwright Chromium 运行。浏览器测试分别下载并重新读入文件，两个浏览器环境位于同一台机器。

~~~sh
python repair/build.py --check
python checks/repair-spots.py --check
node checks/repair-spots.cjs
npm install --ignore-scripts --no-save --no-package-lock playwright-core@1.66.1
npx --no-install playwright-core install chromium
node checks/repair-browser.cjs
~~~

## Related projects · 同类项目

[HDiffPatch](https://github.com/sisong/HDiffPatch/blob/master/README_cn.md) creates binary patches between files or directories. [zsync](https://github.com/cph6/zsync/blob/master/SPEC.md) uses a control file and HTTP ranges. [bin-voter](https://github.com/lanrat/bin-voter) reconstructs a binary from several damaged dumps. LanMend combines two local copies with a separate original holder, who checks what can stay in place before committing to a patch size.

已有项目分别覆盖二进制差分、按范围下载和多份损坏副本合并。这里的重点是修复方从两份本地副本标出差异，原件方无需取得副本，便能检查保留内容是否相符并确认补片大小。
