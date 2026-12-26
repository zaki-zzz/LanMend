# Finish offline · 离线补齐

[中文操作](#zh) · [Beta 7](https://github.com/zaki-zzz/LanMend/releases/tag/v0.1.0-beta.7) · [Results / 实测记录](offline-results.json)

**The sender shut down after the last block arrived.** The receiver can finish assembling the file from its checkpoint alone. **The transfer stopped halfway.** An old or incomplete local copy may supply the rest. Once the receiver has the block list, neither check needs an invitation or a connection to the sender.

## Desktop

1. On the receiving computer, open **History → Refresh → Finish offline** for a paused or interrupted transfer. Keep the original destination free. Leave space for one full working copy alongside the checkpoint.
2. Click **Check local data** with the file field empty. If anything is missing, use **Choose file** to select one local copy and check again. The readout shows how much of the desired file each source covers.
3. When **Missing** reaches zero, check the destination and expected SHA-256, then click **Verify and save**. LanMend checks each block again, writes a temporary file, reads it back and verifies the whole file before publishing it. An existing destination blocks the save. The selected local copy stays unchanged.
4. Refresh History to see the verified result. If data is still missing, try a different copy or use **Resume** with a fresh invitation. Unsuccessful checks keep the checkpoint.

**Upgrading from Beta 6 or earlier?** Resume the original transfer online once with a Beta 7 receiver and a fresh invitation. This lets the receiver save the block list for that destination. Keep the checkpoint and local task database together. LanMend retains the latest accepted list per destination while the job is unfinished. The prebuilt [Beta 6 browser recovery pages](RESCUE.md) match only their respective Beta 6 release archives.

<a id="zh"></a>
## 桌面操作

**最后一块收到了，组装时程序却退出了。** 重新打开应用，单靠断点就有机会完成。**传到一半，发送方已经下线。** 本机的旧文件或残缺副本也可能有缺少的分块。只要接收端已经保存了分块清单，检查和补齐都无需新邀请，也不用连接发送方。

1. 在接收电脑上打开 **历史 → 刷新**，找到已暂停或上次中断的任务，点 **离线补齐**。原目标路径应空着，断点所在磁盘还要能容纳一份完整的工作副本。
2. 先把文件栏留空，点 **检查本地数据**。如果还有缺块，点 **选择文件**，选一份本地副本，再检查一次。界面会分别显示断点和本地文件能提供多少数据。
3. **还缺** 降为零时，核对目标路径和预期的 SHA-256，再点 **校验并保存**。程序重新核验分块，写入临时文件，再从磁盘回读。整份文件校验通过才会保存到原路径。已有同名文件时会停止，所选的本地副本保持原样。
4. 刷新历史即可查看结果。还有缺块时，可以换一份本地副本，或用新邀请联网 **继续**。检查未通过时会保留断点。

**从第六版或更早版本升级？** 请先用第七版接收端和新邀请在原路径联网继续一次，让接收端存下分块清单。保留断点和本机任务数据库。对于未完成的任务，每个目标路径保留最近一次接收确认的清单。预先制作的[第六版网页修复页](RESCUE.md)只适用于各自对应的第六版原始发布包。

## Command line · 命令行

Use the original destination recorded in History. Omit the last argument to use only the checkpoint. The commands below illustrate a preview followed by a save with a local copy.

目标路径要与历史记录一致。省略最后一个参数即只使用断点。下例先检查，再用同一份本地副本补齐。

```sh
relay check-offline "copy.bin" "older.bin"
relay finish-offline "copy.bin" "older.bin"
```

`check-offline` returns JSON and exits successfully even when bytes are missing. `finish-offline` checks again. If data is missing it prints the counts, returns a nonzero exit code and leaves the destination empty. `Sum` is the expected SHA-256. `Cached + Donor + Missing = Size` in bytes. A matching block can fill several identical positions, so these counts measure output coverage.

即使还缺数据，`check-offline` 也会正常返回 JSON。`finish-offline` 会重新检查。若仍有缺块，会输出统计并以非零状态退出，不生成目标文件。`Sum` 是预期的 SHA-256。`Cached`（断点）、`Donor`（本地文件）、`Missing`（缺少）三项字节数之和等于 `Size`（目标文件大小）。同一个块可以复用到多个内容相同的位置，因此这里统计的是能填满多少目标字节。

## What can match? · 哪些数据能用？

The receiver checks the registered checkpoint first. It can also read one regular file up to 256 GiB outside the checkpoint directory. Choose a local disk file. LanMend does not search other folders. It matches complete blocks by length and SHA-256, so blocks can change order. It checks 4 MiB boundaries aligned to the start and, if the lengths differ, a second set aligned to the end of the target. A short final block is tried at its original offset and at the end of the selected file.

程序先检查已登记的断点，再按需读取用户选定的一份普通文件。该文件须在断点目录以外，大小不超过 256 GiB。请选择本机磁盘上的文件。程序不会搜索其他目录。匹配依据是完整分块的长度和 SHA-256，所以顺序可以变。先从文件开头按 4 MiB 分块检查，长度不同时再按照两份文件末尾对齐后的位置检查。最后一块不足 4 MiB 时，会检查它在原文件中的位置和所选文件的末尾。

An insertion or deletion can leave intact blocks on both sides of the edit. The two alignments can find those blocks. Edits inside a block, or several shifts at unrelated offsets, can leave gaps. LanMend needs a complete match for every target block.

一次插入或删除可能保留改动前后两侧的完整块，两端对齐有机会找回这些块。块内被改动，或者多处改动造成不同程度的错位，都可能留下缺块。每个目标块都要完整匹配才能保存。

## Two tests on each platform · 每个平台各做两项实验

Both tests start a real transfer over loopback on a hosted runner. Before the offline finish, the scripts stop the sender and remove the synthetic source. The results cover command-line execution of the desktop binaries. They do not measure physical network outages or independent users.

两项实验都在云端运行器上通过本机回环发起真实传输。离线补齐前，脚本会结束发送进程并删除合成原件。下表记录桌面程序的命令行测试，未模拟物理断网，用户实测另计。

| GitHub Actions | [Assembly interrupted twice / 两次中断组装](assembly.py) | [Reversed blocks / 分块倒序](finish_offline.py) |
|---|---|---|
| [Windows x64](https://github.com/zaki-zzz/LanMend/actions/runs/51895332811) | 128 MiB verified · 0 B left | 128 + 128 MiB verified |
| [Ubuntu 22.04 x64](https://github.com/zaki-zzz/LanMend/actions/runs/51895332909) | 128 MiB verified · 0 B left | 128 + 128 MiB verified |
| [macOS arm64](https://github.com/zaki-zzz/LanMend/actions/runs/51895332816) | 128 MiB verified · 0 B left | 128 + 128 MiB verified |

**Assembly.** The test kills the receiver twice while it is writing the final 128 MiB file. The second attempt reclaims the first partial working copy. A fresh receiver finishes from cached blocks alone, verifies the saved digest and leaves zero staging bytes.

**中断组装。** 测试在写出 128 MiB 成品的过程中两次强制结束接收进程。第二次组装时，程序清理了第一次留下的工作副本。重开后，单靠断点即可补齐，保存后摘要一致，暂存目录无残留。

**Reversed blocks.** The receiver pauses with the first 128 MiB of a 256 MiB sample. The script writes the other 32 blocks in reverse order to an ordinary file. With the checkpoint alone, 128 MiB is missing. Flipping one byte in that local file leaves 4 MiB missing and prevents a save. Restoring the byte allows completion. The script also checks overwrite refusal and verifies that the local file is unchanged.

**分块倒序。** 256 MiB 样本收到前 128 MiB 后暂停。脚本把后半段的 32 个分块按相反顺序写成一份普通文件。只用断点还缺 128 MiB。把所选文件中的一个字节改掉，还缺 4 MiB，无法保存。改回原值后，文件补齐并通过整体验证。脚本还验证了拒绝覆盖已有文件，所选副本内容不变。

### Reproduce · 复现

From the repository root, replace `EXE` with the path to the extracted Beta 7 executable. The scripts create disposable test files. The [JSON results](offline-results.json) contain the [source commit](https://github.com/zaki-zzz/LanMend/commit/f9c51f9fb1b3691f00d0decf0fed97cae5916d95), run IDs and executable digests. Use the release checksum list for the compressed archives.

在仓库根目录执行，将 `EXE` 换成第七版解压后的可执行文件路径。脚本会自行生成临时测试文件。[JSON 记录](offline-results.json)包含源码提交、运行编号、可执行文件摘要和两次中断时的临时文件大小。校验压缩包时请用发布页的校验清单。

```sh
python -B checks/assembly.py EXE --offline
python -B checks/finish_offline.py EXE
```

### Related tools · 已有工具

[Syncthing](https://github.com/syncthing/docs/blob/main/users/syncing.rst) can reuse matching blocks from local files during synchronization. [torram](https://github.com/vbuell/torram) combines chunks from incomplete torrent files. [zsync](https://github.com/cph6/zsync) uses a control file and can take an existing local file as input. LanMend ties the block list to a paused receive job, so the receiver can check one selected copy and finish at the recorded destination after the sender leaves.

Syncthing 同步时可复用本机已有的匹配块，torram 能合并多份未下载完的种子文件数据，zsync 使用控制文件，也可指定本地旧文件作为输入。LanMend 将分块清单和接收任务关联，发送方离线后，可以在历史记录中选一份本地副本检查并补齐到原路径。
