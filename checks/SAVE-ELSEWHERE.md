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
