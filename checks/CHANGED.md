# Two versions, one resume path · 两个版本与同一恢复路径

The Windows beta 3 receiver paused the guide sample at 128 MiB. We stopped the sender, flipped one bit in the first byte of each of the first 32 blocks (4 MiB each), and restarted both programs with a new invitation. Size and path stayed the same. We then reversed the changes at the sender.

|Step / 操作|Reused / 复用|Received / 新传|Result / 结果|
|---|---:|---:|---|
|Resume changed version / 接收新版|0 MiB|256 MiB|New version verified / 新版校验通过|
|Restore original at occupied name / 原名被占用时恢复原件|—|—|Refused, new file unchanged / 拒绝覆盖，新版不变|
|Rename completed version, retry original / 新版改名后恢复原件|128 MiB|128 MiB|Both versions verified / 两份均校验通过|

Changing 32 bytes led to a complete download. Returning to the original bytes and destination allowed recovery of the earlier partial copy. The script independently computes SHA-256 for each source and destination. This test covers the CLI on one Windows computer over loopback with a controlled pause between sessions. Both versions are synthetic. No file changes during a live transfer.

Windows 第三版在 128 MiB 处暂停。退出两端，在前 32 个 4 MiB 分块的首字节各翻转一位，文件名和大小都不变。重新启动并使用新邀请后，改过的文件完整重传了 256 MiB。恢复原件前，先给已完成的新版换一个名字，就能保留两个版本。脚本分别计算源文件和成品的 SHA-256。本次在一台 Windows 电脑上用命令行回环测试，改动发生在两次传输之间。

## Repeat / 复现

Use Python 3.11+ on Windows, a writable working directory with 2 GiB free, and the [beta 3 Windows ZIP](https://github.com/zaki-zzz/LanMend/releases/tag/v0.1.0-beta.3). Run [the script](changed_source.py) from the repository root. It checks the release archive digest before extracting Relay.exe, uses an isolated application directory, and removes its own temporary files after the run.

在 Windows 上准备 Python 3.11 或更新版、2 GiB 可用空间和第三版 Windows 压缩包。在仓库根目录运行下方命令。脚本核对压缩包摘要，使用独立应用目录，结束时清理自行生成的临时文件。

~~~powershell
py -3.13 -B checks/changed_source.py LanMend-windows-amd64.zip
~~~

AI-assisted test and documentation / 测试与文档使用 AI 辅助。
