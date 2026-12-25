# A retained half-file with zsync · 保留半个文件再用 zsync 下载

[LanMend receipts / 收据](seeded-win.json) · [rsync comparison / 对照](BASIS.md) · [zsync manual / 手册](https://manpages.debian.org/bookworm/zsync/zsync.1.en.html) · [Input and range checks / 数据复核](zsync_receipts.py)

With one changed byte inside the saved half, zsync requested an extra **4 KiB** while LanMend received an extra **4 MiB**. Changing the last byte cost both tools the same file payload because neither had that half yet.

改动已保存部分的首字节，zsync 多取了 **4 KiB**，LanMend 多收了 **4 MiB**。改末字节时，两者收到的文件内容一样多，因为后半段原本就要下载。

|Operation / 操作|zsync inclusive ranges / 闭区间|zsync bytes / 字节|LanMend bytes / 字节|
|---|---|---:|---:|
|Flip first / 改首字节|0–4095, 134217728–268435455|134,221,824|138,412,032|
|Flip last / 改末字节|134217728–268435455|134,217,728|134,217,728|
|Return to original after either edit / 两次切回原稿各自用量|134217728–268435455|134,217,728|134,217,728|

## How to repeat · 复现方法

1. Generate 256 MiB using Python's Random(1019) and 256 successive calls to randbytes(1 << 20). Keep the first 128 MiB separately as prefix.bin. For each trial flip one byte with XOR 1. Use a fresh output directory with only the seed.
2. Serve sample.bin and its control file from a different directory over loopback HTTP with single and multipart range support. Run `zsyncmake -b 4096 sample.bin` there. In the output directory run `zsync -i prefix.bin -q http://127.0.0.1:PORT/sample.bin.zsync` using the server port. Log the file ranges served, excluding multipart framing, control files and HTTP headers.
3. Move the completed file aside, restore the original source, rebuild the control file and repeat with the same prefix. Check SHA-256 for each output and the retained seed.

用 Python 的 Random(1019) 连续生成 256 个 1 MiB 数据块，保留前 128 MiB 为独立种子。分别对首、末字节异或 1。源目录用上述命令制作控制文件，通过支持多范围响应的本机 HTTP 服务分发。每轮从只含种子的输出目录下载，记录文件响应区间，排除协议和控制文件开销。移走成品后，换回原稿重建控制文件，再下载并核对成品和种子的 SHA-256。

## Evidence · 证据范围

Devin reported the zsync 0.6.2 measurements from Ubuntu 22.04.5. Each edit and return was run once. The separate seed survived all four downloads. In another interrupted trial on the original, restarting without `-i` used a 138,412,032-byte logical .part file and fetched bytes 138412032–268435455. The .part disappeared on completion. The same-host setups differ. LanMend used Windows and an application checkpoint. zsync used a deliberately prepared prefix and a separate control file. The table measures file payload only.

zsync 数据来自 Devin 在 Ubuntu 22.04.5 上运行 0.6.2 版的报告。每个改动和回切各一次，独立种子一直保留。另一次原稿下载中断后，不加 `-i` 重启，程序利用逻辑长度为 138,412,032 字节的 .part，补取 130,023,424 字节，成功后移除 .part。两套实验都在各自单机运行。LanMend 用 Windows 上实际暂停的进度，zsync 的初始前缀由人工构造，另需控制文件。表中只比较文件内容量。

Run `python checks/zsync_receipts.py` to regenerate the hashes, compare them with the Windows records and recompute the inclusive byte totals. The HTTP ranges were transcribed from the run report. The checker does not replay the network requests.

复核脚本重新生成数据，核对四个摘要、Windows 收据和区间字节数。HTTP 区间转录自实验报告，脚本不重放请求。
