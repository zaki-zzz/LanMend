# Save elsewhere · 换位置续传

If the original disk is nearly full, leave its checkpoint there. Use the space on another volume to finish the same file. The original disk must still be readable. You can also change the filename.

原盘空间快满时，保留原盘上的断点，在另一个有空间的盘完成接收。原盘仍要能读取。只改文件名也可以。

## Desktop · 桌面操作

1. Open **History → Refresh → Save elsewhere** on a paused or interrupted job. On the sender, share the exact same file again.
2. Choose a vacant path. Paste a fresh invitation. Click **Review transfer** to check the old and new locations together.
3. Read the local reuse and maximum new payload. Confirm to start. Cancel to keep the selection without requesting file blocks. To abandon this mode, choose **Exit this mode**.

1. 接收端打开 **历史 → 刷新 → 换位置续传**，选中已暂停或上次中断的任务。发送端重新分享内容相同的文件。
2. 指定未占用的新路径，粘贴新邀请，点 **核对待传数据量**。程序会一起核验原位置和新位置的断点。
3. 核对本机复用量与最多新收量，确认后开始。点取消会保留当前选择，不请求文件块。需要普通接收时选择 **退出换位置续传**。

Leave room for two copies plus overhead at the new destination. Verified local blocks are copied, so the old checkpoint remains available and still takes space. The same invitation protocol works with beta 5 senders. The new receiver is required. Only use trusted senders. Skipped requests can reveal which blocks you already have.

新位置仍要留出两份文件和额外开销的空间。通过校验的本地块将复制到新位置，原断点会保留并继续占用原盘空间。发送端可沿用第五版，接收端需要新版。仅对可信发送方使用，对方可能据此推断你已有的分块。

## CLI

Read one invitation line from standard input per command. Treat it as private. The preview prints JSON with the manifest digest in `Sum`, verified local bytes in `Reused` and planned payload bytes in `Received`. The transfer recomputes the plan. Its final argument is a whole number of MiB (0–262144). A zero limit permits local completion only.

每次命令从标准输入读取一行私密邀请。预览输出 JSON，Sum 是清单中的整份文件摘要，Reused 为本地通过校验的字节数，Received 为预计要接收的字节数。执行时重新核算。最后一个参数是整数 MiB 上限（0–262144），填 0 仅允许完全本地组装。

~~~text
relay plan-from "A/sample.bin" "B/new.bin"
relay resume-from "A/sample.bin" "B/new.bin" 128
~~~

The cap applies to requested **file payload per attempt**. The manifest, TLS, HTTP and network retries still use bandwidth. An over-budget attempt stops before the first block request. A missing original checkpoint, a different full-file digest or zero usable bytes stops the operation. Every cached index must match its own length and SHA-256. Overlaps count once. A block classified as local can never be fetched from the sender during that attempt. If it disappears from both locations the transfer stops, even after confirmation. Request a new plan to proceed. Final publication requires the whole-file hash and a vacant target.

上限只计**本次请求的文件内容**。清单、TLS、HTTP 和网络重试仍会产生流量。若超额，首个文件块请求前即停止。原断点找不到、整份文件摘要不符或两处均无可用块时停止。按块位置、长度和 SHA-256 核验，重叠块只算一次。本轮已判为本地命中的块不会向发送方请求。如果确认后两处都读不到该块，就停止并重新核算。整份校验通过且目标未占用后才发布成品。

[Loopback test / 回环测试](resume_from.py) · [Union and late changes / 断点并集与确认后变化](../move_test.go)

## Measurements · 实测

[Source commit](https://github.com/zaki-zzz/LanMend/commit/663c6e2eb8fdadf2fc262685157a2b8bb4029437) · [Single checkpoint](save-elsewhere.json) · [Two checkpoints](two-places.json) · [Explore in a browser](https://zaki-zzz.github.io/LanMend/move/?en)

A fresh ordinary receive in another folder fetched 256 MiB of file data. Save elsewhere fetched 128 MiB. We flipped a byte in block 7 of the original checkpoint. A 128 MiB ceiling stopped the next attempt before any block request. Raising it to 132 MiB completed the transfer. Finally, resuming in the original directory still worked. Each test used a separate invitation on loopback.

256 MiB 样本传到一半，换目录普通接收重新传了 256 MiB，换位置续传只补 128 MiB。随后在原断点第 7 号块改坏一个字节。设置 128 MiB 的限额时，没有发出任何文件块请求。限额提高到 132 MiB 即完成。最后回到原目录还能续传。每次使用新邀请，在单机回环上运行。

The table counts **actual downstream bytes** forwarded by a separate process, including TLS and HTTP. It excludes reverse traffic, network headers and retransmission below the TCP stream. These are single runs per environment. The macos-latest job built its own binary. The Mac download is the macOS 15 build.

表中单位为字节，由进程外计量器统计实际下行数据。含 TLS 和 HTTP 开销，不含反向数据、网络包头和更底层的重传。每个环境各跑一次。Mac 下载包取自固定在 macOS 15 的构建，另用 macos-latest 独立构建验证。

| Run / 点击查看 | Ordinary / 普通 | New path / 换位置 | Preview / 预览 | Refused / 超额 | Repair / 修复 |
|---|---:|---:|---:|---:|---:|
| [Windows x64](https://github.com/zaki-zzz/LanMend/actions/runs/51870047824) | 268,816,671 | 134,408,845 | 6,251 | 6,251 | 138,610,690 |
| [Ubuntu 22.04 x64](https://github.com/zaki-zzz/LanMend/actions/runs/51870047803) | 268,835,965 | 134,422,973 | 6,251 | 6,251 | 138,621,286 |
| [macOS 15 arm64](https://github.com/zaki-zzz/LanMend/actions/runs/51870047865) | 268,830,799 | 134,421,207 | 6,251 | 6,251 | 138,624,818 |
| [macos-latest arm64](https://github.com/zaki-zzz/LanMend/actions/runs/51870987778) | 268,839,365 | 134,421,207 | 6,251 | 6,251 | 138,624,686 |

## Overlap test · 两个断点合并

[Windows script](two_places.py) · [Raw bytes and separate Ubuntu report](two-places.json)

Start with two beta 5 trial pauses. For a controlled test, keep A’s blocks 0–31 and arrange B’s blocks at 24–55 from the same sample. Damage one byte in A’s block 27. B has a verified copy. There are 31 valid blocks in A, 32 in B and 7 in both. The union contains 56 blocks. A 31 MiB limit stops file requests. A 32 MiB limit retrieves the remaining eight blocks and passes whole-file verification. On Ubuntu, Devin used a separately written fixture on the same source revision. Both runs measured 6,251 downstream bytes on refusal and 33,612,247 on completion.

用第五版各暂停一次，A 保留 0–31 号块，B 人工布置同一样本的 24–55 号块。A 的第 27 号块改坏一个字节，B 仍有完好副本。两处分别有 31、32 个有效块，重叠 7 个，去重得到 56 个。31 MiB 上限时没有请求文件块，32 MiB 时只补 8 块并完成整份校验。Ubuntu 上由 Devin 另写脚本，对同一版本的代码进行复测。两次测试拒绝时下行均为 6,251 字节，完成时均为 33,612,247 字节。

~~~text
python checks/resume_from.py PATH_TO_BETA6
python checks/two_places.py PATH_TO_BETA5 PATH_TO_BETA6
~~~

## Related implementations · 已有实现

[rsync](https://github.com/RsyncProject/rsync/blob/master/rsync.1.md) supports alternate basis directories. [rclone](https://rclone.org/docs/#max-transfer-sizesuffix) exposes transfer limits and cutoff modes. [LANSyncBox](https://github.com/LisseldeE/LANSyncBox) documents indexed block resume. LanMend binds the review to the set of missing block indices across two explicitly chosen checkpoints. A worker cannot silently substitute a new download for a local block that disappears after review.

rsync 可指定其他对照目录，rclone 提供传输限额和停止策略，LANSyncBox 已有分块续传。这里将用户核对的范围落实到两处断点合并后的缺块编号。确认后若本来能在本地读取的块消失，程序会停止，不能临时增加补传请求。
