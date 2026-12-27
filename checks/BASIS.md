# What does a saved half buy you?
# 保存了一半，接下来还要传多少？

[Rebuild the same inputs with four chunking strategies · 四种分块策略复测同组输入](cdc-lab/README.md)

[How does zsync use a half-file? · zsync 的半文件复用实测](ZSYNC.md)

[rsync data / 数据](rsync-basis.json) · [LanMend seeded data / 低重复数据](seeded-win.json) · [LanMend demo runs / 演示数据](versions-hosted.json) · [Ubuntu run](https://github.com/zaki-zzz/LanMend/actions/runs/51817051349) · [rsync manual](https://download.samba.org/pub/rsync/rsync.1)

**rsync can reuse the prefix and keep it for later.** For the last-byte edit in our highly repetitive demo, rsync sent under 1 MiB of literal data. LanMend received 128 MiB. Our demo works for checking a pause at a known point. Its repeated pattern makes it a poor proxy for other files.

**rsync 也能复用前半段并保留它。** 演示文件含大量重复字节，只改末字节时 rsync 新传的数据不到 1 MiB，LanMend 收到 128 MiB。演示文件方便核对固定暂停位置，但数据分布影响很大。

|Input / 输入|Byte flipped / 改动|rsync partial|rsync copy|LanMend opt-in / 开启复用|
|---|---|---:|---:|---:|
|Demo / 演示|First / 首|787,136|781,632|138,412,032|
|Demo / 演示|Last / 末|775,552|775,552|134,217,728|
|Seeded / 低重复|First / 首|134,234,816|134,234,816|138,412,032|
|Seeded / 低重复|Last / 末|134,223,232|134,223,232|134,217,728|

Each entry is one observation in **bytes**. We compare rsync's Literal data and LanMend's Received file content. Both exclude protocol costs. The rsync algorithm can reuse matching content at other offsets. LanMend checks 4 MiB blocks at the same offset. The first byte invalidates its entire first block. These tests measure payload only. Timing, disk costs and real networks need separate tests.

每格实测一次，单位为**字节**。rsync 取 Literal data，LanMend 取 Received，均不含协议开销。rsync 可以从不同位置匹配内容。LanMend 只按相同位置复用 4 MiB 分块，因此改首字节会补传整个首块。耗时、磁盘开销和实际网络表现需另测。

## Return to the original · 切回原件

We moved the edited output aside, restored the input and ran again. Every file was verified independently with SHA-256. The partial directory lost its basis on success. The copy directory retained it. For the first two columns we specified the same directory with different options. No file was manually restored there.

移开改动版成品，恢复原始源文件后再次传输。所有成品单独核对 SHA-256。前两列使用同一路径和不同参数。partial 模式成功后清掉了参考文件，copy 模式仍保留它，全程没有手动补回。

|Return after either edit / 两种改动后切回|rsync partial|rsync copy|LanMend|
|---|---:|---:|---:|
|Demo / 演示|268,435,456|770,048|134,217,728|
|Seeded / 低重复|268,435,456|134,223,232|134,217,728|

## Reproduce · 复现

- [rsync script](rsync_basis.py) uses local paths on Ubuntu with rsync 3.2.7, --no-whole-file --stats and either --partial-dir=.parts or --copy-dest=.parts. Both start with an explicitly seeded 128 MiB file. The copy option requires arranging and keeping this basis. It does not create a checkpoint during an interruption. Ubuntu 上强制启用增量算法，两种方式均预置 128 MiB 文件。copy 需要安排并保留参考目录，本实验未验证自动中断保存。
- [LanMend demo](VERSIONS.md) uses an actual beta 3 pause. [Seeded test](seeded_basis.py) creates a disposable ledger and 32 blocks directly. It uses the same Windows desktop build for sender and receiver, ed3b1a3. Both scenarios use loopback. 演示文件实际暂停，低重复对照直接在临时目录写入登记表和 32 块缓存。后者收发均为 Windows 版 ed3b1a3，全程回环。
- Both tools use identical inputs and vacant destinations. Each source is 256 MiB, with name, size and modification time held constant across edits. Seeded input uses Python Random(1019) in 256 calls of 1 MiB each. 两边源文件摘要相同，目标路径均空闲。修改前后名称、大小和时间戳一致。固定种子文件每次生成 1 MiB，共 256 次。

~~~sh
python -B checks/rsync_basis.py
python -B checks/seeded_basis.py PATH_TO_DESKTOP_BINARY
~~~

AI assisted with implementation and reporting. 实现和报告使用了 AI 辅助。
