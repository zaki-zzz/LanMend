# How much can 32 changed bytes cost? · 改动 32 字节，要多传多少？

On Windows, a single edit inside one cached block cost 4 MiB. Spreading the same 32 byte changes across the 32 saved blocks cost **128 MiB**. The file still verified every time.

在 Windows 上，32 字节落在同一块里，只需多收 4 MiB。每块各改 1 字节，就要多收 **128 MiB**。16 次恢复后，成品都与源文件一致。

| Layout / 改动分布 | Invalid blocks / 失效块 | Reused / 复用 MiB | Received / 新收 MiB | Extra / 多收 MiB |
|---|---:|---:|---:|---:|
| Clean / 无改动 | 0 | 128 | 128 | 0 |
| Contiguous / 连续 | 1 | 124 | 132 | 4 |
| Straddle a boundary / 横跨块边界 | 2 | 120 | 136 | 8 |
| Separate / 分散 | 2 | 120 | 136 | 8 |
| Separate / 分散 | 4 | 112 | 144 | 16 |
| Separate / 分散 | 8 | 96 | 160 | 32 |
| Separate / 分散 | 16 | 64 | 192 | 64 |
| Separate / 分散 | 32 | 0 | 256 | 128 |

Each row ran once for [beta 2 → 3](scatter23.jsonl) and once for [beta 3 → 3](scatter33.jsonl). Both peers switched together. Counts are application payload on loopback. Wire overhead, latency, reboot recovery and failure rates on real devices require separate measurements.

每行分别跑一次双端升级、一次同版重开。表中统计本机回环上的文件数据量。协议开销、时延、整机重启、真实设备失败率需要独立测量。

## Reproduce · 复现

Unpack [beta 2](https://github.com/zaki-zzz/LanMend/releases/tag/v0.1.0-beta.2) and [beta 3](https://github.com/zaki-zzz/LanMend/releases/tag/v0.1.0-beta.3) into separate folders. From the root of the current checkout, run with Python 3 and at least 1 GiB free in a private directory.

分别解压两版程序，在当前源码根目录运行，按实际路径替换下面的程序名。在自己独占的目录中预留至少 1 GiB。

```powershell
python checks/scatter.py .\beta2\Relay.exe .\beta3\Relay.exe
python checks/scatter.py .\beta3\Relay.exe .\beta3\Relay.exe
```

The [script](scatter.py) pauses a generated 256 MiB transfer at 128 MiB. It verifies all 32 cached chunks against the source before toggling the low bit of each selected byte. The boundary case changes 16 bytes on each side. Other edits start 4 KiB into each affected block. New processes reconnect with a fresh invitation. The script checks both byte counts and independently computes the final SHA-256.

脚本创建 256 MiB 样本，传到一半暂停。先逐块核对全部缓存，随后翻转选中字节的最低位。跨界组在边界两侧各改 16 字节，其余组从每个受影响块内 4 KiB 处开始。重开两端，换新邀请续传，再核对复用量、新收量和最终 SHA-256。

## Related work · 对照背景

[Syncthing](https://docs.syncthing.net/users/syncing.html#blocks) describes hash-based block reuse with file-size-dependent block sizes. [Breakpoint-http](https://github.com/Fourwenwen/Breakpoint-http) demonstrates chunked uploads and resume. Our question is how the *placement* of damage affects a fixed 4 MiB checkpoint after restarting both peers. This table measures LanMend alone.

Syncthing 已有按哈希复用分块的机制，块大小随文件大小变化。Breakpoint-http 展示了分块上传与续传。本实验控制改动总量，专门观察两端重开后，损坏位置怎样影响 LanMend 固定 4 MiB 分块的复用量。

[Five isolated Linux container runs / 五轮 Linux 双容器记录](bridge3.json) · [CI](https://github.com/zaki-zzz/LanMend/actions/runs/51792011995) · [Local Windows window and four 64 MiB runs / Windows 本机窗口与四轮试跑](window3.json) · [Hosted Windows window check failed / 云端 Windows 窗口检查失败](https://github.com/zaki-zzz/LanMend/actions/runs/51790994610)

AI-assisted test design and implementation. 测试设计和实现使用了 AI 辅助。
