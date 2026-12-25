# Four bytes in the wrong places · 四个字节落在哪里？

[Browser lab](https://zaki-zzz.github.io/LanMend/?en#lab) · [网页实验](https://zaki-zzz.github.io/LanMend/?zh#lab) · [Desktop guide / 桌面指南](../TESTING.md)

The same four edited bytes can cost an extra 4 MiB or 16 MiB on the desktop. The receiver validates whole blocks. If one byte in a saved block fails the check, that block needs another download.

同样改动 4 字节，桌面版会额外接收 4 MiB 或 16 MiB。接收端逐块校验，只要某一块中有一个字节出错，就需要重新接收这一整块。

## Desktop · 桌面版

|Cached edit / 缓存改动|Reused / 复用|Received / 新收|Extra / 额外|
|---|---:|---:|---:|
|None / 无|128 MiB|128 MiB|0|
|4 adjacent bytes / 4 字节连续|124 MiB|132 MiB|4 MiB|
|1 byte per block / 4 块各 1 字节|112 MiB|144 MiB|16 MiB|

The published beta 3 CLI stopped at 128 MiB of the 256 MiB guide sample. We closed both processes, changed only the cache, started new processes with a new invitation and resumed at the same path. We tried each case once on Windows and once on Ubuntu. All six copies matched the original SHA-256. An independent Devin run supplied the Ubuntu measurements. Each host used loopback. We still need reports from people with two physical computers.

第三版命令行程序传到 256 MiB 样本的一半时暂停。退出两端，仅改缓存，再启动两端，用新邀请恢复到原路径。Windows 和 Ubuntu 各做 3 次单机回环测试，6 份成品的 SHA-256 都与原件一致。Ubuntu 数据由 Devin 独立运行并报告。真实双机试用仍在招募中。

[Windows receipts / Windows 数据](four-win.jsonl) · [Script / 脚本](scatter.py) · [Earlier 32-byte experiment / 之前的 32 字节测试](SCATTER.md)

Use a verified [beta 3 executable](https://github.com/zaki-zzz/LanMend/releases/tag/v0.1.0-beta.3) and 2 GiB free. Run this command from the repository root, with the path to the binary in place of RELAY. The spread pattern touches zero-based block indices 0, 2, 4 and 6.

核对第三版可执行文件并预留 2 GiB 空间。在仓库根目录执行以下命令，将 RELAY 换成程序路径。分散改动的块编号从零起算，为 0、2、4、6。

~~~sh
python checks/scatter.py --four RELAY
~~~

## Browser · 网页版

|Cached edit / 缓存改动|Blocks fetched on resume / 恢复请求块数|Reused / 复用|Received / 新收|
|---|---:|---:|---:|
|None / 无|8|512 KiB|512 KiB|
|One block / 集中|9|448 KiB|576 KiB|
|Four blocks / 分散|12|256 KiB|768 KiB|

The web page fetches a different, public 1 MiB sample in 64 KiB blocks. It stops after eight verified writes to IndexedDB. Applying the edit and reloading rechecks the saved blocks against a static manifest. We compare the SHA-256 of the assembled sample at completion. The totals count file payload, excluding transport overhead and failed requests. A fresh verified block counts once. The browser test covers HTTP recovery from this site. It does not exercise peer discovery or the desktop protocol.

网页从本站分块下载另一份 1 MiB 样本，每块 64 KiB。8 块校验并写入 IndexedDB 后暂停。应用改动并刷新后，按清单逐块复验，最后核对合并文件的 SHA-256。每块只计一次通过校验的文件数据，不计协议开销和失败请求。网页实验仅验证本站 HTTP 样本修复，不涉及设备发现或桌面传输协议。

[Fixture generator / 样本生成器](web_sample.py) · [Browser tests / 浏览器测试](lab.cjs) · [CI / 在线核查](../.github/workflows/trial.yml)

[react-upload-indexeddb](https://github.com/frankvane/react-upload-indexeddb) demonstrates persistent browser chunks. [resumable-download](https://github.com/Papercusp/resumable-download) covers HTTP resume and checksum verification. Here the visitor can vary damage placement and compare the cost across block sizes. 前两个项目已演示持久化分块或 HTTP 续传校验。本页用相同字节数的不同损坏分布，展示两种分块大小下的补收量。

AI assisted with implementation and testing. 实现和测试使用 AI 辅助。
