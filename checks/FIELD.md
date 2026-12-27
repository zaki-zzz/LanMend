# How much survived the interrupted block? · 中断时实际保住了多少？

[English](#run-the-trial) · [中文](#运行实测) · [Raw receipts / 原始回执](field-win.json) · [Contract / 规格](../SPEC.md)

```sh
python -B reproduce.py
```

Python 3.10+ · Offline. The `field` rows reconcile both endpoints from three Windows runs. One machine, two processes, TLS over loopback. The cross-volume runs used two volumes on that machine. All numbers in the first six data columns are MiB.

Python 3.10+ 可离线复算。输出中的 `field` 逐轮核对发送端和接收端数据。三次均在同一台 Windows 机器用两个进程走 TLS 回环。前六列数值单位为 MiB。

| Trial / 试跑 | Saved checkpoint / 断点 | Resume / 普通补传 | Copy A / 副本甲 | Copy B / 副本乙 | Salvage / 抢救补传 | Saved / 少传 | Cut excess / 中断多写 B |
|---|---:|---:|---:|---:|---:|---:|---:|
| Across volumes / 跨卷 | 128 | 128 | 64 | 48 | 16 | 112 | 2,105,102 |
| Same volume / 同卷 | 128 | 128 | 64 | 48 | 16 | 112 | 2,903,943 |
| Across volumes / 跨卷 | 124 | 132 | 68 | 48 | 16 | 116 | 5,988,110 |

Workers can finish in a different order. In the last trial one fewer block survived. Copy A filled the extra gap. Recovery took longer than ordinary resume in the first two local trials. The measured benefit is **file content saved** with those particular copies.

并发写盘会改变已保存块数。最后一次少保住一块，副本甲恰好补上了这 4 MiB。前两次本机抢救用时比普通续传更长。这里量到的收益是给定两份副本时**少传的文件内容**。

## Run the trial

Use a source build from this revision. Beta 7 predates these commands. You need the Go toolchain specified in go.mod, a C compiler and Python 3.10+. Allow 2 GiB free for a local run. Use a fresh output directory every time.

```sh
go build -trimpath -tags cli -o lanmend .
python -I -B checks/field_loopback.py ./lanmend --out field-results
python -I -B checks/field_pair.py field-results/sender.json field-results/receiver.json
```

On Windows replace `lanmend` with `lanmend.exe`. To use different scratch locations append `--checkpoint-parent DIR1 --destination-parent DIR2` to the second command. The driver creates and checks disposable directories under both parents. It also records a sample of the receiver's logical file sizes at roughly 50 ms intervals. Sampling can miss peaks. Logical sizes do not measure allocated blocks.

### Two operators on a trusted private LAN

1. Build the same revision at both ends. On the sender replace the example address with its own private IPv4. Run `./lanmend field-send 192.168.1.10 sender.json`. Leave it running.
2. On the receiver run `./lanmend field-receive receiver.json` and paste the fresh invitation as one line into standard input. Optionally pass two existing directories after the report filename. Keep the invitation private. It grants access to the sample for the session. Avoid shell arguments, recordings and issue comments.
3. Wait for successful receiver exit before pressing Enter on the sender. Pair the two new reports offline with `python -I -B checks/field_pair.py sender.json receiver.json`. For a failed trial start over with fresh filenames. Each transfer session has a 30-minute limit. Hosts must already allow the connection.
4. If you share a result, review the two JSON files first. State separately whether you used distinct physical machines, network medium, storage layout and any failure. The matching run ID only links the records. Private IPs cannot establish hardware separation or authenticate the operators.

## 运行实测

需要 go.mod 指定的 Go 工具链、C 编译器、Python 3.10+ 和约 2 GiB 临时空间。Beta 7 不含这套命令。Windows PowerShell 同机测试如下，每次用新的输出目录。

```powershell
go build -trimpath -tags cli -o lanmend.exe .
py -3 -I -B checks/field_loopback.py .\lanmend.exe --out field-results
py -3 -I -B checks/field_pair.py field-results/sender.json field-results/receiver.json
```

第二条命令末尾可加 `--checkpoint-parent 目录甲 --destination-parent 目录乙` 指定两个临时目录的位置。脚本核对清理结果，约每 50 毫秒采样一次接收端逻辑文件大小。采样可能漏掉瞬时峰值，逻辑大小与实际占用也有差别。

### 局域网双机操作

1. 两端编译同一版本。发送端执行 `.\lanmend.exe field-send 192.168.1.10 sender.json`，将示例地址换成发送机在可信局域网内的私有 IPv4，保持窗口打开。
2. 接收端执行 `.\lanmend.exe field-receive receiver.json`，可在命令末尾追加旧断点和新目标各自的父目录。启动后私下传递邀请，粘贴到接收端，按回车。邀请可用于本次样本访问，勿放进命令行参数、录像或公开讨论。
3. 接收端成功退出后，再到发送端按回车。将两份 JSON 放在一起，执行 `py -3 -I -B checks/field_pair.py sender.json receiver.json`。每轮最多 30 分钟，需要网络允许两端连接。失败后换一组新文件名重新试跑。
4. 分享前检查两份回执。另行注明实际设备数、网络介质、磁盘布局和失败情况。回执只能关联同一轮，私有 IP 无法证明用了两台物理机，也无法证明操作者身份。

## What is counted · 计量口径

- Each 256 MiB clean transfer and both successful recoveries undergo a fresh SHA-256 read. A separate interrupted attempt keeps the declared 4 MiB length but caps each requested block from index 32 at 2 MiB. The receiver must detect unexpected EOF. This is a controlled HTTP body interruption. Wi-Fi and power remain on.
- Both recoveries reopen that exact checkpoint. Only the second can use synthetic ranges [120,192) and [188,240) MiB. The first matching source receives credit once. Each stage sends a 4,391 B manifest. Salvage added 576 B of map data in these runs. Cut excess measures body bytes accepted by the sender's HTTP writer minus retained bytes. TLS, TCP and retransmissions remain unmeasured.
- 全量对照及两次恢复都重新读取成品校验 SHA-256。中断阶段从第 32 块起按零基编号保留 4 MiB 声明长度，每个响应最多写 2 MiB，让接收端读到提前结束。无线网和电源保持正常。
- 同一份断点复用两次，仅第二次增加 [120,192) 和 [188,240) MiB 两份合成副本，交叠内容只计一次。每阶段清单 4,391 字节，三次抢救各另传 576 字节分块地图。中断多写量等于发送端已接受的响应正文减去有效断点。未测 TLS、TCP 开销或重传。

### Related tools · 已有方法

[Toxiproxy](https://github.com/Shopify/toxiproxy#limit_data) can truncate a stream. [iperf3](https://software.es.net/iperf/invoking.html) can collect server output. [rsync](https://download.samba.org/pub/rsync/rsync.1) can reuse partial files. This test applies a cut to specific file blocks, counts surviving verified blocks and compares two recoveries from that same checkpoint. The table compares LanMend modes only.

上述工具分别已有流截断、双端输出和残片复用能力。本测试按文件块截断，核算保住的完整块，复用同一份断点比较两种恢复方式。表格仅比较 LanMend 自身的两种模式。
