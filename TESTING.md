# Test recovery · 断点续传测试

[Beta 6 sample and steps](https://zaki-zzz.github.io/LanMend/move/?en) · [第六版样本与步骤](https://zaki-zzz.github.io/LanMend/move/?zh) · [Receipts / 收据](checks/SAVE-ELSEWHERE.md)

## Beta 5 · 第五版

[Quick trial on two computers](https://zaki-zzz.github.io/LanMend/trial/?en&quick) · Send one 256 MiB sample. Quit both apps at the automatic halfway pause and measure how much comes over after reopening.

[双机快测](https://zaki-zzz.github.io/LanMend/trial/?zh&quick) · 只传一个 256 MiB 样本。传到一半自动暂停时退出两端应用，重开后看看还要传多少。

**Windows + Linux** · SHA256SUMS.txt　**Mac arm64** · SHA256SUMS-macos.txt

Use a new empty folder on the receiver. Turn on **Trial only**, wait for the automatic pause, quit both apps and share the unchanged sample again. In **History → Refresh**, resume the same destination with the new invitation and the pause turned off. After **Verified**, check this run’s output in the browser and enter the two byte counts. A matching file can still be a full retransfer. Only the receiver should [report the outcome](https://github.com/zaki-zzz/LanMend/issues/new?template=quick5.yml), even if the apps never opened.

接收端使用全新空目录，勾选「仅试用」。等到自动暂停，两端都退出应用。发送端重新分享同一份样本。接收端在「历史 → 刷新」里选原路径续传，换新邀请并取消暂停选项。显示已校验后，在浏览器核对本次收到的成品，填入两项字节数。即使文件一致，也可能全量重传。只由接收方[反馈一次](https://github.com/zaki-zzz/LanMend/issues/new?template=quick5.yml)，应用打不开也可反馈。

The quick trial is a separate self-report. GitHub publishes your account and selections. The browser never sends the local check or counts to GitHub. Keep invitations private. To run the offline guide checks with Node, playwright-core and Playwright Chromium, use `node checks/quick.cjs`.

快测单独统计，数据来自参与者自报。GitHub 会公开账号和选项。网页不会把本地校验结果或字节数发送到 GitHub。请保密邀请。已安装 Node、playwright-core 和 Playwright Chromium 时，运行 `node checks/quick.cjs` 可离线检查指南。

## One computer · 单机试跑

Open the verified beta 5 app. Choose **Try locally → Run local test**. Keep 256 MiB free in temporary storage. Relay creates a 64 MiB sample and interrupts its own loopback transfer near halfway. It starts a new session, checks saved blocks and verifies the finished file. The two byte counts should add up to 64 MiB. No personal file, LAN peer or invitation is required. The app removes its temporary folder on completion or cancellation. Force-quitting can leave temporary files. No results are sent automatically.

打开已核对的第五版应用，选择 **单机试跑 → 开始单机试跑**，预留 256 MiB 临时空间。程序用 64 MiB 临时样本在本机传输，过半后模拟中断，重新连接、检查分块并校验。复用量与新接收量之和应为 64 MiB。无需私人文件或第二台设备。完成或取消后清理临时文件，强制退出可能留下文件。不会自动上传结果。

[Optional local report · 自愿反馈单机结果](https://github.com/zaki-zzz/LanMend/issues/new?template=local5.yml). GitHub displays your account publicly. This test covers one machine only. Keep LAN trials separate. GitHub 会公开显示账号，单机结果与双机试用分开统计。

## Two computers, one interruption

[Interactive guide](https://zaki-zzz.github.io/LanMend/trial/) · [中文试用页](https://zaki-zzz.github.io/LanMend/trial/?zh) · [Downloads](https://github.com/zaki-zzz/LanMend/releases) · [中文说明](#双机中断测试) · [Optional feedback](https://github.com/zaki-zzz/LanMend/issues/new?template=trial5.yml)

This is a volunteer test of an experimental transfer tool. Budget 10–15 minutes. Use two computers you control on a trusted private network. No administrator rights or changes to your security settings are needed. Stop at any time. The beta is unsigned and the macOS build is not notarized. Skip the test if your OS blocks the app. Do not bypass OS protections. A missing native window is a useful result.

1. Download the package for your platform, compare its SHA-256 with the release checksum and extract it in a new private directory. The app window is called Relay. Beta 5 includes the Ubuntu 22.04 x64 build in SHA256SUMS.txt. Open Relay.exe on Windows, Relay.app on macOS or relay on Linux. Select English or 简体中文. Do not run it as root. For beta 1 use the [original form](https://github.com/zaki-zzz/LanMend/issues/new?template=trial.yml).
2. On the sender, [save the sample in your browser](https://zaki-zzz.github.io/LanMend/trial/#send) or run the included make_sample.py with Python 3 in an empty folder. Both produce the same 256 MiB file. Keep at least 1 GiB free on the receiver. Share only this sample. Never test with personal files, cloud sync folders or a public network.
3. On the sending computer select **Send**, the sample and the sender’s private IPv4 on this network. Start sharing. Send the invitation only to your other device over a trusted private channel. Anyone with this invitation and access to the sender can retrieve the file while sharing is active.
4. On the other computer select **Receive**, choose a fresh directory and an unused destination filename. Paste the invitation. Start a timer and receive. For a first attempt, let it finish. Note whether the app verifies the result. After stopping the timer you can [check the received bytes locally](https://zaki-zzz.github.io/LanMend/trial/#receive). A sender can stop sharing at any time.
5. Optional recovery trial. Use another unused destination. Close both apps around halfway through the transfer. If it finishes too fast, follow the controlled pause instructions below on another unused destination. Reopen both, share the unchanged sample again, and paste the **new** invitation with the **same second destination** from History. Look for a verified result and reused bytes greater than zero. Record approximate time after restart.
6. Stop sharing and clear the invitation from your clipboard. Remove only your test directories when done. If interrupted, hidden partial data may remain inside them. The local history keeps destination paths. No automatic telemetry. No file is automatically opened or unzipped.

On one computer, run the executable with the arguments **doctor --json** and **benchmark --json** from a terminal instead. The benchmark makes its own disposable 64 MiB sample and checks a real loopback resume. A local result cannot confirm a two-computer transfer.

## 双机中断测试

自愿参与，随时停止。只在你拥有的可信私网电脑上运行。测试包未签名，macOS 版未经公证，如果系统拦截请停止，不要关闭防护。

1. 核对下载包 SHA-256，在空目录解压。窗口里显示 Relay。选简体中文。在[试用页](https://zaki-zzz.github.io/LanMend/trial/?zh#send)直接生成 256 MiB 样本，也可用 Python 3 运行 make_sample.py 生成相同内容。接收端预留 1 GiB，勿用真实资料或同步盘。
2. 发送端选文件与本机局域网 IPv4，开始分享。仅通过可信私密渠道把邀请发给另一台设备。接收端指定新的保存路径，粘贴邀请，计时直到看到已校验。停止计时后可用[本地核对](https://zaki-zzz.github.io/LanMend/trial/?zh#receive)逐字节验证接收文件。
3. 第二次换一个新目标，进度约一半时关闭两端应用。重新打开后用同一源文件生成新邀请。在接收端历史中选回第二次的原目标，粘贴新邀请。记录是否校验成功、复用字节是否大于零。太快则跳过。无需重启电脑或断开网络。
4. 停止分享，清空剪贴板，清理自己的测试目录。中断可能留下隐藏缓存，历史会保留本机保存路径。单机诊断不计双机成功。

## Optional controlled pause in beta 5 / 第五版可选暂停

If a transfer is too fast, use a new destination for the second transfer. In Receive select “Trial only” before starting. Wait for the 128 MiB pause, quit both applications and follow the restart steps above. The option clears after one use. Use the ordinary receive action when resuming. This is an intentional pause, not a crash. Choose the matching version and method when reporting.

传输过快时，第二次换一个新目标，接收前勾选“仅试用”。等到暂停在 128 MiB 再关闭两端。重开后从历史记录继续，无需再勾选。反馈时请选择对应版本和方式。计划暂停和强行退出分开统计。

## If the source changed while paused / 暂停期间源文件发生变化

[Try one changed byte / 改一字节试用](https://zaki-zzz.github.io/LanMend/trial/#updated)

After a guided pause, share the edited sample with a fresh invitation. In Receive, keep the exact unused destination, turn off Trial only and select **Reuse matching blocks from older versions**. A sender may infer which blocks were skipped. Use this only with a trusted sender. The switch resets after starting. Expect 124 MiB reused and 132 MiB received for the first-byte edit.

原样本在 128 MiB 暂停后，分享改首字节的样本，私发新邀请。接收页选择之前的空目标路径，关闭“仅试用”，勾选**复用旧版本中内容相同的分块**。发送方可能推测哪些块已存在，仅限可信发送方。开始后开关自动重置。预期复用 124 MiB、新收 132 MiB。

To finish the original, share the original bytes again. Check the version with the sender before resuming. A new version can fill the destination with a different file of the same size. To keep both, move the completed new version to a separate unused name in the same folder. Resume the original with the old destination name and a fresh invitation. Leave the partial cache in place.

想继续传原件，先和发送方确认分享的是原来那一版。默认关闭跨版本复用。若新版已经传完并占用了原路径，可以把新版改成同目录下另一个未使用的名字，保留缓存。让发送方重新分享原件，用新邀请恢复到原来的路径。

[Windows beta 3 test and script / Windows 第三版实测与脚本](checks/CHANGED.md)

## If the app will not open / 无法启动

[Short launch form · 启动反馈](https://github.com/zaki-zzz/LanMend/issues/new?template=launch5.yml). For beta 5 only. Choose the affected platform and symptom if you never attempted a transfer. Leave OS protections enabled. GitHub publishes your account. These reports count separately from transfers. A complete transfer report takes precedence if you submit both.

仅限第五版无法启动且未尝试传输的情况。请保留系统防护。自愿选择平台和现象，GitHub 会公开显示账号。启动失败单独统计。若后来补交了传输反馈，优先采用完整反馈。

## Both windows open but no data arrives / 两端都能启动却收不到数据

Keep the sender sharing. Check that both devices are on the same trusted private network and the sender selected its address on that network. Guest networks may isolate devices. If you restarted sharing, pass a fresh invitation privately and reuse the original save path. If the sender identity does not match, stop and confirm it privately. Leave firewall settings alone. If the transfer still fails, the failed attempt is useful feedback. Report only the stage reached in the form.

请保持发送端分享开启。确认两台设备在同一可信私网，发送端选的是这个网络上的地址。访客网络可能隔离设备。如果重新开启了分享，请私下传递新邀请，继续用原保存路径。如果发送方身份不匹配，请停止并私下核实。无需修改防火墙。仍然失败也有参考价值，在表单里选出停在哪一步即可。

Beta 5 distinguishes a connection timeout from a request timeout. Neither message identifies a specific cause. [Controlled Windows and Ubuntu run](checks/INTEROP.md)

第五版会区分建立连接超时和请求超时。单凭超时不能判断原因。[Windows 和 Ubuntu 对照实验](checks/INTEROP.md)

Ubuntu 22.04 needs desktop OpenGL and libwayland-client0. Ubuntu 22.04 需要桌面 OpenGL 和 libwayland-client0。\n\n## Public feedback / 公开反馈

Posting is voluntary. GitHub displays your account publicly. Only submit the requested choices if you consent to aggregate reporting of these outcomes. Please submit one response per participant. Never include invitations, names, IPs, device identifiers, file details, hashes, logs or screenshots. You can edit or delete a post. Already published totals and third-party copies may remain.

反馈会公开显示 GitHub 账号。仅在同意汇总测试结果时提交，每人一份。请勿发布邀请、真实姓名、地址、设备标识、路径、文件内容、日志或截图。可编辑或删除，但已发布的汇总和他人副本可能仍保留。
