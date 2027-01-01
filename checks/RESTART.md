# What survived the link cut?

[中文](#中文) · [Three jobs](https://github.com/zaki-zzz/LanMend/actions/runs/53111750863) · [Receipts](restart-guest.json) · [Published Linux CLI](https://github.com/zaki-zzz/LanMend/releases/tag/fine-cli-2)

A [pilot](https://github.com/zaki-zzz/LanMend/actions/runs/53111343447) found **17 numbered files but only 16 usable blocks**. File 16, counting from zero, had the SHA-256 of an empty file. Counting files would have overstated progress by 4 MiB. The receiver reused 64 MiB and fetched 192 MiB. [Inspect the pilot separately](restart-pilot.json).

## Three cuts on a 256 MiB file

Each row is a separate experiment with two Linux guests on a single GitHub runner. An empty receiver volume gives the full-download control. Resume uses a clone of the interrupted volume. Damage uses another clone with the first byte of one verified block changed to 0xff. The last three columns count newly received file content after boot, in MiB.

| Trigger / 断点 MiB | Files / 块文件数 | Valid / 可用 MiB | Empty / 空盘 | Resume / 续传 | Damage / 改坏一块 |
|---:|---:|---:|---:|---:|---:|
| [64](https://github.com/zaki-zzz/LanMend/actions/runs/53111750863/job/164467042809) | 16 | 64 | 256 | 192 | 196 |
| [128](https://github.com/zaki-zzz/LanMend/actions/runs/53111750863/job/164467042768) | 32 | 128 | 256 | 128 | 132 |
| [192](https://github.com/zaki-zzz/LanMend/actions/runs/53111750863/job/164467042655) | 48 | 192 | 256 | 64 | 68 |

Across these three restarts the receiver fetched **384 MiB** of file content with its checkpoint and **768 MiB** without it. Each single-byte change cost one 4 MiB block. All nine outputs matched a separate digest of the complete file. This comparison excludes the pilot, bytes transferred before the interruption and transport overhead.

The receiver also read Linux [rx_bytes](https://docs.kernel.org/networking/statistics.html) on its guest Ethernet interface around each completed transfer. These counts include traffic beyond the payload. The test rejects values below the payload or more than 12.5% plus 2 MiB above it. Both retries must stay below 256 MiB of RX, so a complete second download would fail. These are test limits for this isolated link.

| Trigger MiB | Empty RX bytes | Resume RX bytes | Damage RX bytes |
|---:|---:|---:|---:|
| 64 | 281,435,034 | 211,025,625 | 215,465,252 |
| 128 | 281,377,981 | 140,688,804 | 145,115,125 |
| 192 | 281,404,022 | 70,362,964 | 74,750,393 |

## Replay the receipts

Run `python -IBS checks/restart_checks.py` from the repository with Python 3.10 or newer. It regenerates each saved block's expected hash by position, checks the one-byte intervention, and verifies the two byte counters, the final hashes and 24 distinct kernel boot records. Run `python -B reproduce.py` for the full offline comparison, including the pilot. Replays use recorded observations.

To repeat the live test on a hosted Ubuntu 24.04 runner, run the [Linux guest restart workflow](../.github/workflows/guest-restart.yml). It needs package and release downloads. The guest disks and invitation stay on the runner. Only the small JSON receipts are uploaded. Block completion can race the link command.

1. The [boot script](guest-boot.sh) verifies the released CLI and builds an initramfs. Both guests communicate over a private [QEMU stream](https://www.qemu.org/docs/master/system/invocation.html) backed by a Unix socket. Each case boots a fresh pair. The sender reads the [same fixture](../make_sample.py).
2. At the requested progress count the [driver](restart_guest_test.py) issues [set_link](https://www.qemu.org/docs/master/interop/qemu-qmp-ref.html) and waits for [carrier loss in the guest](guest-init.sh). It then quits the receiver VM without asking the guest to shut down. The sender was still running when the carrier dropped.
3. The driver copies the stopped disk, checks its hash and inspects saved blocks after ext4 mounts each clone. It compares a resume against the altered clone and an empty volume. The saved progress counter alone never supplies the expected byte count.

## Scope and prior work · 2027-01-01

[rsync](https://rsync.samba.org/ftp/rsync/rsync.1.html) can reuse partial files and [Syncthing](https://docs.syncthing.net/users/syncing.html#temporary-files) can retain temporary files. Our [earlier Windows and Ubuntu test](INTEROP.md) killed a sender process. This test asks how much valid content the released CLI actually reused after carrier loss and a receiver restart. One synthetic file, one hosted machine per pair, one run per trigger. These results do not measure speed, physical Wi-Fi, power failure, storage durability across devices, or a performance lead over other tools.

## 中文

[预试](restart-pilot.json)里出现了 17 个编号文件。编号从 0 开始，第 16 号文件的摘要对应空文件。按文件数推算会多算 4 MiB。程序实际复用 64 MiB，补传 192 MiB。

正式试验在 64、128、192 MiB 三个进度点切断虚拟网卡，等接收系统确认载波消失后退出接收虚拟机。每次用停止后的接收盘复制两份，一份直接恢复，另一份改坏一个有效块的首字节。另取空盘对照。每次都重启两端。第一张表给出逐组正文量，第二张表为接收端虚拟网卡增量，单位是字节。

三次正常续传共接收 **384 MiB** 文件正文，空盘对照共 **768 MiB**。故意损坏一个字节的三次对照各多传 4 MiB。九个成品均重新核过完整摘要。预试、中断前的数据和网络开销单独处理。每对虚拟机共用一台云端主机，不能据此声称已完成双物理机、真实 Wi-Fi 或突然断电测试。

在仓库根目录运行 `python -IBS checks/restart_checks.py`，Python 3.10 以上版本即可离线核对已保存的记录。完整复算含预试，运行 `python -B reproduce.py`。重新传输需要上方工作流。
