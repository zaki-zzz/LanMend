//go:build !cli

package main

import (
	"context"
	"errors"
	"fmt"
	"fyne.io/fyne/v2"
	"fyne.io/fyne/v2/container"
	"fyne.io/fyne/v2/dialog"
	"fyne.io/fyne/v2/widget"
)

type offlinePanel struct {
	*fyne.Container
	file                *widget.Entry
	status, counts, sum *widget.Label
	check, save, browse *widget.Button
	digest              string
}

func (p *offlinePanel) clear() {
	p.save.Disable()
	p.digest = ""
	p.counts.SetText("")
	p.sum.SetText("")
	p.status.SetText("")
}

func (p *offlinePanel) showResult(u *ui, q offlineReport, err error, saved bool) {
	p.clear()
	t := u.tr
	if err != nil && !errors.Is(err, errOfflineIncomplete) {
		p.status.SetText(u.problem(err))
		return
	}
	units := func(n int64) string {
		if n%(1<<20) == 0 {
			return fmt.Sprintf("%d MiB", n>>20)
		}
		return fmt.Sprintf(t("%d B", "%d 字节"), n)
	}
	p.counts.SetText(fmt.Sprintf(t("Checkpoint %s   ·   Local file %s   ·   Missing %s", "断点 %s   ·   本地文件 %s   ·   还缺 %s"), units(q.Cached), units(q.Donor), units(q.Missing)))
	p.sum.SetText("SHA-256   " + q.Sum)
	switch {
	case q.Missing != 0:
		p.status.SetText(t("Try another local file or resume online. Your checkpoint is intact.", "试试另一份本地文件，或联网继续接收。断点已保留。"))
	case saved:
		p.status.SetText(t("Saved and verified. Refresh History to see the result.", "已保存并通过整文件校验。刷新历史即可查看结果。"))
		p.check.Disable()
		p.browse.Disable()
		p.file.Disable()
	default:
		p.digest = q.Sum
		p.status.SetText(t("All blocks found. Check the destination and digest before saving.", "已找齐分块。保存前请核对目标路径和摘要。"))
		p.save.Enable()
	}
}

func (u *ui) offlineView(ctx context.Context, path string) *offlinePanel {
	t := u.tr
	p := &offlinePanel{
		file: widget.NewEntry(), status: note(""), counts: note(""), sum: note(""),
		check:  widget.NewButton(t("Check local data", "检查本地数据"), nil),
		save:   widget.NewButton(t("Verify and save", "校验并保存"), nil),
		browse: widget.NewButton(t("Choose file", "选择文件"), nil),
	}
	p.sum.Wrapping = fyne.TextWrapBreak
	p.save.Importance = widget.HighImportance
	p.save.Disable()
	p.file.SetPlaceHolder(t("Optional old or incomplete copy", "可选，旧版文件或残缺副本"))
	p.file.OnChanged = func(string) { p.clear() }
	p.browse.OnTapped = func() {
		dialog.ShowFileOpen(func(file fyne.URIReadCloser, err error) {
			if err != nil {
				p.clear()
				p.status.SetText(u.problem(err))
				return
			}
			if file != nil {
				defer file.Close()
				p.file.SetText(file.URI().Path())
			}
		}, u.w)
	}
	run := func(save bool) {
		if ctx.Err() != nil || p.check.Disabled() || save && p.digest == "" {
			return
		}
		donor, expected := p.file.Text, p.digest
		p.clear()
		p.file.Disable()
		p.check.Disable()
		p.browse.Disable()
		u.active++
		u.lang.Disable()
		p.status.SetText(t("Checking local blocks…", "正在检查本机分块…"))
		if save {
			p.status.SetText(t("Rechecking blocks and verifying the file…", "正在复核分块并校验整份文件…"))
		}
		go func() {
			q, err := finishOffline(ctx, path, donor, save, expected)
			fyne.Do(func() {
				if u.life.Err() != nil {
					return
				}
				u.active--
				if u.active == 0 {
					u.lang.Enable()
				}
				if ctx.Err() != nil {
					return
				}
				p.file.Enable()
				p.check.Enable()
				p.browse.Enable()
				p.showResult(u, q, err, save)
			})
		}()
	}
	p.check.OnTapped = func() { run(false) }
	p.save.OnTapped = func() { run(true) }
	target := note(path)
	target.Wrapping = fyne.TextWrapBreak
	content := container.NewVBox(
		note(t("Save to the original destination without reconnecting. Existing files stay untouched.", "无需重连，保存到原目标位置。已有文件不会被覆盖。")),
		target, widget.NewSeparator(),
		note(t("Use the checkpoint alone or add a local file to supply missing blocks.", "可单独检查断点，也可选一份本地文件补充缺块。")),
		container.NewBorder(nil, nil, nil, p.browse, p.file),
		p.counts, p.sum, p.status,
	)
	p.Container = container.NewBorder(nil, container.NewGridWithColumns(2, p.check, p.save), nil, nil, container.NewVScroll(content))
	return p
}

func (u *ui) openOffline(path string) {
	ctx, cancel := context.WithCancel(u.life)
	p := u.offlineView(ctx, path)
	d := dialog.NewCustom(u.tr("Finish offline", "离线补齐"), u.tr("Close", "关闭"), p.Container, u.w)
	d.SetOnClosed(cancel)
	size := u.w.Canvas().Size()
	d.Resize(fyne.NewSize(min(float32(570), size.Width-20), min(float32(450), size.Height-20)))
	d.Show()
}
