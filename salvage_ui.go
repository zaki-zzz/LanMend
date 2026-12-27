//go:build !cli

package main

import (
	"fmt"
	"path/filepath"

	"fyne.io/fyne/v2"
	"fyne.io/fyne/v2/container"
	"fyne.io/fyne/v2/dialog"
	"fyne.io/fyne/v2/widget"
)

// Selections stay in memory. Cancel discards changes to the list.
func (u *ui) seedPicker(apply func([]string)) *dialog.ConfirmDialog {
	t := u.tr
	paths := append([]string(nil), u.state.seeds...)
	list := container.NewVBox()
	add := widget.NewButton(t("Add a local copy", "添加本地副本"), nil)
	status := note("")
	var render func()
	render = func() {
		list.RemoveAll()
		for i, path := range paths {
			label := note(path)
			label.Wrapping = fyne.TextWrapBreak
			remove := widget.NewButton(t("Remove", "移除"), func() {
				paths = append(paths[:i], paths[i+1:]...)
				render()
			})
			list.Add(container.NewBorder(nil, nil, widget.NewLabel(fmt.Sprint(i+1)), remove, label))
		}
		status.SetText(fmt.Sprintf(t("%d of %d copies selected", "已选 %d / %d 份副本"), len(paths), maxSeeds))
		if len(paths) < maxSeeds {
			add.Enable()
		} else {
			add.Disable()
		}
	}
	add.OnTapped = func() {
		dialog.ShowFileOpen(func(file fyne.URIReadCloser, err error) {
			if err != nil {
				status.SetText(u.problem(err))
				return
			}
			if file == nil {
				return
			}
			defer file.Close()
			path := file.URI().Path()
			for _, p := range paths {
				if path == p {
					status.SetText(t("Already selected", "已选过此文件"))
					return
				}
			}
			if len(paths) < maxSeeds {
				paths = append(paths, path)
				render()
			}
		}, u.w)
	}
	render()
	tips := note(t("Choose old or incomplete copies. The receiver checks them in order and never modifies them. Use a trusted sender. Skipped data can reveal what you have.", "选择旧版或残缺副本。接收端按顺序检查，保留原件。仅限可信发送方，跳过的分块可能透露已有内容。"))
	body := container.NewBorder(container.NewVBox(tips, widget.NewSeparator()), container.NewVBox(status, add), nil, nil, container.NewVScroll(list))
	d := dialog.NewCustomConfirm(t("Local copies", "本地副本"), t("Apply", "应用"), t("Cancel", "取消"), body, func(ok bool) {
		if ok {
			apply(paths)
		}
	}, u.w)
	size := u.w.Canvas().Size()
	d.Resize(fyne.NewSize(min(float32(540), size.Width-24), min(float32(408), size.Height-24)))
	return d
}

func (u *ui) seedDialog(selection *seedSelection, respond func(bool)) *dialog.ConfirmDialog {
	t, q := u.tr, selection.quote
	row := func(label string, n int64) fyne.CanvasObject {
		val := widget.NewLabel(fmt.Sprintf("%d B", n))
		val.TextStyle = fyne.TextStyle{Monospace: true}
		val.Alignment = fyne.TextAlignTrailing
		name := note(label)
		name.Wrapping = fyne.TextWrapBreak
		return container.NewBorder(nil, nil, nil, val, name)
	}
	sources := container.NewVBox(row(t("Checkpoints", "断点"), q.Checkpoint))
	for i, path := range selection.paths {
		sources.Add(row(fmt.Sprintf("%d   %s", i+1, filepath.Base(path)), q.Copies[i]))
	}
	hash := note("SHA-256   " + q.Sum)
	hash.Wrapping = fyne.TextWrapBreak
	sources.Add(widget.NewSeparator())
	sources.Add(row(t("Chunk maps already read", "已读取分块清单"), q.MapBytes))
	sources.Add(hash)
	sources.Add(note(t("File data only. Connection overhead is extra. Changed local content stops recovery.", "这里只统计文件内容，连接开销另计。若本地内容变化，抢救会停止。")))
	header := container.NewVBox(row(t("Reuse locally", "本机复用"), q.Reused), row(t("Receive up to", "最多新收"), q.Received), widget.NewSeparator())
	body := container.NewBorder(header, nil, nil, nil, container.NewVScroll(sources))
	d := dialog.NewCustomConfirm(t("Review recovery", "核对抢救方案"), t("Receive", "接收"), t("Cancel", "取消"), body, respond, u.w)
	size := u.w.Canvas().Size()
	d.Resize(fyne.NewSize(min(float32(510), size.Width-24), min(float32(420), size.Height-24)))
	return d
}
