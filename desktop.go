//go:build !cli

package main

import (
	"context"
	"errors"
	"fmt"
	"net"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"time"

	"fyne.io/fyne/v2"
	"fyne.io/fyne/v2/app"
	"fyne.io/fyne/v2/container"
	"fyne.io/fyne/v2/dialog"
	"fyne.io/fyne/v2/theme"
	"fyne.io/fyne/v2/widget"
)

func desktop() {
	a := app.NewWithID("lab.starlab.relay")
	w, _ := buildWindow(a)
	if os.Getenv("RELAY_SMOKE") == "1" {
		go func() {
			time.Sleep(1500 * time.Millisecond)
			fyne.Do(func() {
				if frame := w.Canvas().Capture(); frame != nil && !frame.Bounds().Empty() {
					fmt.Println("RELAY_WINDOW_CAPTURE_OK")
				}
				w.Close()
			})
		}()
	}
	w.ShowAndRun()
}

type windowState struct {
	send, ip, out, invite string
	from                  string
	seeds                 []string
	folder, archive       bool
	compact               bool
}
type ui struct {
	state           windowState
	app             fyne.App
	w               fyne.Window
	life            context.Context
	tabs            *container.AppTabs
	lang            *widget.Button
	zh              bool
	active          int
	openDestination func(target, from string, compact bool)
}

func (u *ui) selectDestination(target, from string) {
	u.openDestination(target, from, false)
}

func (u *ui) tr(en, zh string) string {
	if u.zh {
		return zh
	}
	return en
}
func note(s string) *widget.Label {
	l := widget.NewLabel(s)
	l.Wrapping = fyne.TextWrapWord
	return l
}

func buildWindow(a fyne.App) (fyne.Window, *container.AppTabs) {
	u := newRelayUI(a)
	return u.w, u.tabs
}

func newRelayUI(a fyne.App) *ui {
	ctx, closeApp := context.WithCancel(context.Background())
	w := a.NewWindow(brand)
	w.Resize(fyne.NewSize(760, 540))
	u := &ui{app: a, w: w, life: ctx, zh: a.Preferences().Bool("zh")}
	u.state.ip = listenIP()
	w.SetOnClosed(closeApp)
	u.lang = widget.NewButton("", func() {
		if u.active != 0 {
			return
		}
		tab := u.tabs.SelectedIndex()
		u.zh = !u.zh
		a.Preferences().SetBool("zh", u.zh)
		u.render(tab)
	})
	u.render(0)
	return u
}

func (u *ui) render(index int) {
	u.lang.SetText(u.tr("简体中文", "English"))
	u.tabs = container.NewAppTabs(
		container.NewTabItemWithIcon(u.tr("Send", "发送"), theme.UploadIcon(), u.panel(true)),
		container.NewTabItemWithIcon(u.tr("Receive", "接收"), theme.DownloadIcon(), u.panel(false)),
		container.NewTabItemWithIcon(u.tr("History", "历史"), theme.HistoryIcon(), u.records()),
		container.NewTabItemWithIcon(u.tr("Try locally", "单机试跑"), theme.MediaPlayIcon(), u.rehearsal()),
	)
	u.tabs.SelectIndex(index)
	header := container.NewBorder(nil, nil, nil, u.lang, widget.NewRichTextFromMarkdown("## "+brand))
	caption := note(u.tr("Private network   /   TLS 1.3   /   SHA-256   /   Four workers", "私有网络   /   TLS 1.3   /   SHA-256   /   四路并发"))
	u.w.SetContent(container.NewPadded(container.NewBorder(container.NewVBox(header, caption), nil, nil, nil, u.tabs)))
}

func (u *ui) records() fyne.CanvasObject {
	t := u.tr
	list := container.NewVBox(note(t("Refresh to display local receive records. Paths stay on this computer.", "刷新后显示本机接收记录，文件路径只保留在这台电脑。")))
	reload := widget.NewButtonWithIcon(t("Refresh", "刷新"), theme.ViewRefreshIcon(), func() {
		items, e := history()
		list.RemoveAll()
		if e != nil {
			list.Add(note(e.Error()))
			return
		}
		if len(items) == 0 {
			list.Add(note(t("No records yet.", "暂无记录。")))
		}
		for _, record := range items {
			state := record.State
			if u.zh {
				state = map[string]string{"paused": "已暂停", "interrupted": "上次已中断", "receiving": "接收中", "verified": "已校验", "cancelled": "已取消"}[state]
			}
			detail := fmt.Sprintf("%s  ·  %.1f / %.1f MiB", state, float64(record.Done)/(1<<20), float64(record.Total)/(1<<20))
			if record.Compact {
				detail += t("  ·  Compact", "  ·  单文件断点")
			}
			action := widget.NewButton(t("Resume", "继续"), func() {
				u.openDestination(record.Path, "", record.Compact)
			})
			if record.State == "verified" || record.State == "receiving" {
				action.Disable()
			}
			actions := container.NewHBox(action)
			if !record.Compact && (record.State == "paused" || record.State == "interrupted") {
				actions.Add(widget.NewButton(t("Save elsewhere", "换位置续传"), func() {
					u.selectDestination("", record.Path)
				}))
				actions.Add(widget.NewButton(t("Finish offline", "离线补齐"), func() {
					u.openOffline(record.Path)
				}))
			}
			label := note(record.Path)
			label.Wrapping = fyne.TextWrapBreak
			list.Add(container.NewVBox(label, container.NewBorder(nil, nil, nil, actions, note(detail))))
			list.Add(widget.NewSeparator())
		}
	})
	return container.NewPadded(container.NewBorder(container.NewVBox(
		note(t("Last 50 destinations. Finish offline checks local data. Resume and Save elsewhere need a fresh invitation.", "最近 50 个目标路径。“离线补齐”只检查本地数据。“继续”和“换位置续传”需要新邀请。")), reload), nil, nil, nil, container.NewVScroll(list)))
}

func (u *ui) problem(err error) string {
	t := u.tr
	var connection *net.OpError
	var request *url.Error
	hasConnection := errors.As(err, &connection)
	hasRequest := errors.As(err, &request)
	switch {
	case errors.Is(err, errUseCompact):
		return t("This checkpoint uses compact storage. Select Compact receive and keep the same path.", "这是单文件断点。请勾选“单文件断点接收”，保留原保存路径。")
	case errors.Is(err, errUseRegular):
		return t("This checkpoint uses separate blocks. Clear Compact receive to resume.", "这是普通分块断点。请取消勾选“单文件断点接收”后继续。")
	case errors.Is(err, errCompactChanged):
		return t("The compact file is missing, shared or changed. Check your storage or choose a new path.", "单文件断点已丢失、被共享或发生变化。请检查存储设备，或选择新的保存路径。")
	case errors.Is(err, errCompactVersion):
		return t("The compact checkpoint belongs to another file. Resume the original file or choose a new path.", "单文件断点与当前文件不符。请继续接收原文件，或选择新的保存路径。")
	case errors.Is(err, errSeeds):
		return t("Choose up to eight regular files outside the checkpoint folders, at most 256 GiB combined.", "请选择断点目录外的普通文件，最多八份，合计不超过 256 GiB。")
	case errors.Is(err, errSeedChanged):
		return t("A local copy changed. Review recovery again.", "本地副本已变化，请重新核对抢救方案。")
	case errors.Is(err, errSeedMap):
		return t("Cannot read a recovery map. Check the connection and the sender version.", "未能读取抢救清单，请检查连接和发送端版本。")
	case errors.Is(err, errNoOffline):
		return t("No local block list. Resume once with this version and a fresh invitation.", "没有本机分块清单。请先用新版和新邀请继续一次接收。")
	case errors.Is(err, errOfflineChanged):
		return t("The local data changed. Check again before saving.", "本地数据已变化，保存前请重新检查。")
	case errors.Is(err, errOfflineDonor):
		return t("Choose a regular file outside the checkpoint folder, up to 256 GiB.", "请选择断点目录以外、不超过 256 GiB 的普通文件。")
	case errors.Is(err, errOfflineMismatch):
		return t("File verification failed. No output saved. Resume with a trusted sender.", "整份文件未通过校验，未保存。请联系可信的发送方继续接收。")
	case errors.Is(err, errNoCheckpoint):
		return t("No saved progress matches this file at the original path. Check the history entry and invitation.", "原路径找不到与当前文件匹配的断点。请核对历史记录和邀请。")
	case errors.Is(err, errSameDestination):
		return t("Choose another destination or use Resume in History for the original path.", "请换个保存位置。要存到原路径，请在历史中选“继续”。")
	case errors.Is(err, errCacheChanged):
		return t("Saved blocks changed after review. Check the transfer again.", "核对后分块发生变化，请重新检查待传数据量。")
	case errors.Is(err, errNoReuse):
		return t("No usable blocks remain. To receive the entire file, exit this mode first.", "没有可复用的分块。若要完整接收文件，请先退出换位置续传。")
	case errors.Is(err, errTrialSource):
		return t("Trial pause needs the guide sample. For other files leave it off.", "试用暂停仅支持向导中的样本。其他文件请取消勾选。")
	case errors.Is(err, errSenderCertificate):
		return t("Sender certificate does not match. Stop and confirm a fresh invitation privately with the sender.", "发送方证书不匹配。请停止传输，私下与发送方核对新邀请。")
	case hasConnection && connection.Op == "listen":
		return t("Cannot start sharing on this address. Select this computer’s current LAN address.", "无法在此地址开启分享。请选择本机当前的局域网地址。")
	case hasConnection && connection.Op == "dial" && connection.Timeout():
		return t("Connection timed out. Check sharing and the sender’s LAN address. Guest Wi-Fi may isolate devices. Keep your firewall on.", "连接超时。检查分享状态和发送方局域网地址。访客网络可能隔离设备，请保持防火墙开启。")
	case (hasRequest && request.Timeout()) || errors.Is(err, context.DeadlineExceeded):
		return t("Request timed out. Check sharing, then retry with the same save path. Use a new invitation if sharing restarted.", "请求超时。确认分享仍开启，保留原保存路径重试。重新分享后请使用新邀请。")
	case hasConnection || hasRequest:
		return t("Connection failed. Check the sender’s LAN address and keep sharing. If sharing restarted, use a new invitation.", "连接失败。请检查发送方局域网地址，保持分享开启。重启分享后请用新邀请。")
	case errors.Is(err, os.ErrPermission):
		return t("Access denied. Select a folder you control.", "没有访问权限，请选择自己可读写的目录。")
	}
	switch err.Error() {
	case "choose an unused destination":
		return t("File already exists. Choose a different name. Existing files are never replaced.", "目标文件已存在，请换一个文件名。不会覆盖原文件。")
	case "invalid invitation", "local IP required", "404 Not Found":
		return t("Check the sender privately and paste a fresh, complete invitation.", "请私下核对发送方，重新粘贴完整的新邀请。")
	case "409 Conflict":
		return t("The shared file changed. Ask the sender to share it again.", "源文件已变更，请重新分享。")
	}
	return t("Error • ", "错误 • ") + err.Error()
}

func (u *ui) panel(sender bool) fyne.CanvasObject {
	t := u.tr
	path, token, ip := widget.NewEntry(), widget.NewPasswordEntry(), widget.NewSelectEntry(localAddresses())
	ip.SetText(u.state.ip)
	ip.OnChanged = func(s string) { u.state.ip = s }
	status := note(t("Ready", "就绪"))
	bar := widget.NewProgressBar()
	action := t("Receive / resume", "接收或继续")
	label := t("Save to", "保存到")
	hint := t("Save to an unused path. Use the same path to resume. Folder transfers arrive as ZIP files.", "请指定未使用的文件名，继续时保持路径不变。文件夹将保存为 ZIP。")
	path.SetPlaceHolder(t("New file path including name", "完整文件路径及新文件名"))
	token.SetPlaceHolder(t("Paste the sender's private invitation", "粘贴发送方的私密邀请"))
	pick := widget.NewButtonWithIcon(t("Folder", "目录"), theme.FolderOpenIcon(), nil)
	paste := widget.NewButton(t("Paste", "粘贴"), func() { token.SetText(u.w.Clipboard().Content()) })
	mode := widget.NewCheck(t("Receive as ZIP", "保存为 ZIP"), nil)
	pickDir := func() {
		dialog.ShowFolderOpen(func(uri fyne.ListableURI, err error) {
			if err != nil {
				status.SetText(err.Error())
				return
			}
			if uri == nil {
				return
			}
			p := uri.Path()
			if !sender {
				p = filepath.Join(p, saveName(u.state.from, mode.Checked))
			}
			path.SetText(p)
		}, u.w)
	}
	pick.OnTapped = pickDir
	discover := widget.NewButtonWithIcon(t("Find local senders", "搜索附近发送方"), theme.SearchIcon(), nil)
	discover.OnTapped = func() {
		discover.Disable()
		go func() {
			entries, e := nearby(u.life)
			fyne.Do(func() {
				if u.life.Err() != nil {
					return
				}
				discover.Enable()
				msg := t("No announcements found. You can still paste an invitation.", "未检测到广播，仍可直接粘贴邀请。")
				if e != nil {
					msg = e.Error()
				} else if len(entries) > 0 {
					msg = strings.Join(entries, "\n") + t("\n\nConfirm the sender privately. An invitation is still required.", "\n\n请私下核对发送方，并获取邀请。")
				}
				dialog.ShowInformation(t("Local addresses", "局域网地址"), msg, u.w)
			})
		}()
	}
	trial := widget.NewCheck(t("Trial only: pause the guide sample at 128 MiB", "仅试用：样本接收到 128 MiB 时暂停"), nil)
	previous := widget.NewCheck(t("Reuse matching blocks from older versions", "复用旧版本中内容相同的分块"), nil)
	compact := widget.NewCheck(t("Compact receive (one temporary file)", "单文件断点接收（节省磁盘空间）"), nil)
	copies := widget.NewButton(t("Local copies", "本地副本"), nil)
	// Keep the checkpoint format explicit when another mode is active.
	updateModes := func() {
		if compact.Checked {
			trial.Disable()
			previous.Disable()
			copies.Disable()
		} else {
			trial.Enable()
			previous.Enable()
			copies.Enable()
		}
		if trial.Checked || previous.Checked {
			compact.Disable()
		} else {
			compact.Enable()
		}
	}
	warning := note(t("Trusted senders only. Skipped blocks can reveal which parts you already have.", "仅限可信发送方。对方可通过跳过的分块推测你已有的内容。"))
	warning.Hide()
	previous.OnChanged = func(v bool) {
		if v {
			trial.SetChecked(false)
			warning.Show()
		} else {
			warning.Hide()
		}
		updateModes()
	}
	trial.OnChanged = func(v bool) {
		if v {
			previous.SetChecked(false)
		}
		updateModes()
	}
	options := container.NewVBox(trial, previous, warning)
	var extra fyne.CanvasObject = container.NewVBox(container.NewGridWithColumns(2, discover, copies), options)
	if sender {
		action = t("Start sharing", "开始分享")
		label = t("Source", "发送内容")
		hint = t("Only share test files with trusted people. Anyone with the invitation can read this file for up to one hour.", "仅向可信对象发送测试文件。持有邀请的人在一小时内都可读取文件。")
		path.SetText(u.state.send)
		path.OnChanged = func(s string) { u.state.send = s }
		mode.SetText(t("Share a folder as a temporary ZIP", "将文件夹打成临时 ZIP 发送"))
		mode.Checked = u.state.folder
		chooseFile := func() {
			dialog.ShowFileOpen(func(r fyne.URIReadCloser, err error) {
				if err != nil {
					status.SetText(err.Error())
					return
				}
				if r != nil {
					defer r.Close()
					path.SetText(r.URI().Path())
				}
			}, u.w)
		}
		switchSource := func(folder bool) {
			u.state.folder = folder
			if folder {
				pick.SetText(t("Folder", "目录"))
				pick.OnTapped = pickDir
				path.SetPlaceHolder(t("Select a folder", "请选择目录"))
			} else {
				pick.SetText(t("File", "文件"))
				pick.OnTapped = chooseFile
				path.SetPlaceHolder(t("Select a regular file", "请选择普通文件"))
			}
		}
		switchSource(mode.Checked)
		mode.OnChanged = func(v bool) { path.SetText(""); switchSource(v) }
		extra = container.NewBorder(nil, nil, widget.NewLabel(t("Local IPv4 (127.0.0.1 = this PC)", "本机 IPv4（127.0.0.1 仅限单机）")), nil, ip)
		token.SetPlaceHolder(t("Invitation appears when ready", "准备就绪后生成邀请"))
		token.Disable()
		paste.SetText(t("Copy", "复制"))
		paste.Disable()
		paste.OnTapped = func() { u.w.Clipboard().SetContent(token.Text) }
	} else {
		path.SetText(u.state.out)
		token.SetText(u.state.invite)
		path.OnChanged = func(s string) { u.state.out = s }
		token.OnChanged = func(s string) { u.state.invite = s }
		mode.Checked = u.state.archive
		mode.OnChanged = func(v bool) {
			u.state.archive = v
			if v && filepath.Base(path.Text) == "received.bin" {
				path.SetText(filepath.Join(filepath.Dir(path.Text), "received.zip"))
			}
			if !v && filepath.Base(path.Text) == "received.zip" {
				path.SetText(filepath.Join(filepath.Dir(path.Text), "received.bin"))
			}
		}
	}
	var stop context.CancelFunc
	pause := widget.NewButton(t("Stop", "停止"), func() {
		if stop != nil {
			stop()
		}
	})
	if !sender {
		pause.SetText(t("Pause", "暂停"))
	}
	pause.Disable()
	start := widget.NewButton(action, nil)
	start.Importance = widget.HighImportance
	instructions := note(hint)
	exitMove := widget.NewButton(t("Exit this mode", "退出换位置续传"), nil)
	var pathMode fyne.CanvasObject = mode
	if !sender {
		source := note("")
		source.Wrapping = fyne.TextWrapBreak
		banner := container.NewBorder(nil, nil, nil, exitMove, source)
		pathMode = container.NewVBox(container.NewHBox(mode, compact), banner)
		compact.Checked = u.state.compact
		showMode := func() {
			n := len(u.state.seeds)
			if n > 0 || u.state.from != "" {
				compact.Hide()
			} else {
				compact.Show()
			}
			updateModes()
			copies.SetText(fmt.Sprintf(t("Local copies (%d)", "本地副本（%d）"), n))
			if n > 0 {
				trial.SetChecked(false)
				previous.SetChecked(false)
				options.Hide()
				if u.state.from == "" {
					banner.Hide()
					mode.Show()
				} else {
					mode.Hide()
					source.SetText(t("Original checkpoint · ", "原断点 · ") + u.state.from)
					banner.Show()
				}
				instructions.SetText(t("Review matching copies before receiving. Use a trusted sender. Skips may reveal matches.", "接收前核对本地副本与待传量。仅限可信发送方，跳过的分块可能透露已有内容。"))
				start.SetText(t("Review recovery", "核对抢救方案"))
				return
			}
			if u.state.from == "" {
				banner.Hide()
				mode.Show()
				options.Show()
				if compact.Checked {
					instructions.SetText(t("Allow space for the file and metadata. Resume with this path, Compact receive and a fresh invitation.", "请预留文件和元数据所需空间。续传时保留原路径和单文件断点选项，粘贴新邀请。"))
				} else {
					instructions.SetText(hint)
				}
				start.SetText(action)
				return
			}
			options.Hide()
			mode.Hide()
			instructions.SetText(t("Choose a new path and paste a fresh invitation for the same file. Review the byte counts before receiving.", "请选择新路径，粘贴同一文件的新邀请。接收前可以核对待传字节数。"))
			source.SetText(t("Original checkpoint · ", "原断点 · ") + u.state.from)
			banner.Show()
			start.SetText(t("Review transfer", "核对待传数据量"))
		}
		compact.OnChanged = func(v bool) {
			u.state.compact = v
			showMode()
		}
		copies.OnTapped = func() {
			u.seedPicker(func(paths []string) { u.state.seeds = paths; showMode() }).Show()
		}
		u.openDestination = func(target, from string, useCompact bool) {
			if path.Disabled() {
				return
			}
			u.state.from = from
			u.state.seeds = nil
			mode.SetChecked(false)
			trial.SetChecked(false)
			previous.SetChecked(false)
			compact.SetChecked(useCompact)
			path.SetText(target)
			token.SetText("")
			status.SetText(t("Ready", "就绪"))
			bar.SetValue(0)
			showMode()
			u.tabs.SelectIndex(1)
			if target == "" {
				u.w.Canvas().Focus(path)
			} else {
				u.w.Canvas().Focus(token)
			}
		}
		exitMove.OnTapped = func() { u.selectDestination("", "") }
		showMode()
	}
	start.OnTapped = func() {
		p, c, addr, folder := path.Text, token.Text, ip.Text, mode.Checked
		if p == "" || (!sender && c == "") {
			status.SetText(t("Check the path and invitation.", "请检查路径与邀请。"))
			return
		}
		if !sender && folder && !strings.HasSuffix(strings.ToLower(p), ".zip") {
			status.SetText(t("Choose a .zip filename.", "请使用 .zip 文件名。"))
			return
		}
		ctx, cancel := context.WithCancel(u.life)
		stop = cancel
		opts := receiveOptions{trial: !sender && trial.Checked, previous: !sender && previous.Checked, compact: !sender && compact.Checked}
		if !sender && u.state.from != "" {
			opts = receiveOptions{from: u.state.from, review: u.reviewMove}
			exitMove.Disable()
		}
		if !sender && len(u.state.seeds) > 0 {
			selection := &seedSelection{paths: append([]string(nil), u.state.seeds...)}
			opts = receiveOptions{from: u.state.from, seeds: selection, review: func(ctx context.Context, _ Receipt) error {
				return u.confirmTransfer(ctx, func(respond func(bool)) *dialog.ConfirmDialog { return u.seedDialog(selection, respond) })
			}}
		}
		previous.SetChecked(false)
		trial.SetChecked(false)
		copies.Disable()
		compact.Disable()
		previous.Disable()
		trial.Disable()
		start.Disable()
		pause.Enable()
		pick.Disable()
		mode.Disable()
		path.Disable()
		ip.Disable()
		token.Disable()
		paste.Disable()
		u.active++
		u.lang.Disable()
		bar.SetValue(0)
		status.SetText(t("Preparing…", "正在准备…"))
		if opts.seeds != nil {
			status.SetText(t("Checking local copies and requesting chunk maps…", "正在检查本地副本并读取分块清单…"))
		}
		go func() {
			defer cancel()
			var e error
			var r Receipt
			if sender {
				send := share
				if folder {
					send = shareFolder
				}
				e = send(ctx, p, addr, func(code string) {
					fyne.Do(func() {
						if ctx.Err() == nil {
							token.SetText(code)
							paste.Enable()
							status.SetText(t("Sharing. Keep this window open.", "分享中，请保持窗口开启。"))
						}
					})
				})
			} else {
				r, e = transferWith(ctx, c, p, func(d, total int64) {
					fyne.Do(func() {
						if u.life.Err() != nil {
							return
						}
						bar.SetValue(float64(d) / float64(total))
						status.SetText(fmt.Sprintf("%.1f / %.1f MiB", float64(d)/(1<<20), float64(total)/(1<<20)))
						if d == total {
							status.SetText(t("Verifying the entire file…", "正在校验完整文件…"))
						}
					})
				}, opts)
			}
			stopped := ctx.Err() != nil
			fyne.Do(func() {
				if u.life.Err() != nil {
					return
				}
				u.active--
				if u.active == 0 {
					u.lang.Enable()
				}
				updateModes()
				start.Enable()
				pause.Disable()
				pick.Enable()
				mode.Enable()
				path.Enable()
				ip.Enable()
				if sender {
					token.SetText("")
					paste.Disable()
				} else {
					exitMove.Enable()
					token.Enable()
					paste.Enable()
				}
				switch {
				case e == errTrialPaused:
					token.SetText("")
					status.SetText(t("Trial paused at 128 MiB. Reopen both apps. Choose History → Refresh → Resume and paste a new invitation.", "已暂停在 128 MiB。重开两端应用，选择历史 → 刷新 → 继续，粘贴新邀请。"))
				case stopped && e != nil || errors.Is(e, context.Canceled) || errors.Is(e, http.ErrServerClosed):
					status.SetText(t("Stopped", "已停止"))
				case e != nil:
					status.SetText(u.problem(e))
				default:
					bar.SetValue(1)
					token.SetText("")
					status.SetText(fmt.Sprintf(t("Verified • reused %d bytes • received %d bytes", "已校验 • 复用 %d 字节 • 新接收 %d 字节"), r.Reused, r.Received))
				}
			})
		}()
	}
	return container.NewPadded(container.NewVScroll(container.NewVBox(instructions, pathMode, widget.NewLabel(label), container.NewBorder(nil, nil, nil, pick, path), extra, container.NewBorder(nil, nil, nil, paste, token), widget.NewSeparator(), container.NewGridWithColumns(2, start, pause), bar, status)))
}
