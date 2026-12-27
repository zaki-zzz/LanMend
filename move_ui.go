//go:build !cli

package main

import (
	"context"
	"fmt"
	"path/filepath"

	"fyne.io/fyne/v2"
	"fyne.io/fyne/v2/container"
	"fyne.io/fyne/v2/dialog"
	"fyne.io/fyne/v2/widget"
)

func saveName(from string, archive bool) string {
	if from != "" {
		return filepath.Base(from)
	}
	if archive {
		return "received.zip"
	}
	return "received.bin"
}

func (u *ui) moveDialog(plan Receipt, respond func(bool)) *dialog.ConfirmDialog {
	t := u.tr
	bytes := func(n int64) string {
		return fmt.Sprintf(t("%d bytes (%.2f MiB)", "%d 字节（%.2f MiB）"), n, float64(n)/(1<<20))
	}
	body := container.NewVBox(
		widget.NewLabel(t("Reuse locally   ", "本机复用   ")+bytes(plan.Reused)),
		widget.NewLabel(t("Receive up to   ", "最多新收   ")+bytes(plan.Received)),
		widget.NewSeparator(),
		note(t("File data only. The original checkpoint stays in place.", "仅计算文件内容。原断点将保留。")),
		note(t("Continue only with a trusted sender. Skipped blocks can reveal which parts you have.", "仅当你信任发送方时继续。对方可通过跳过的分块推测你已有的内容。")),
	)
	d := dialog.NewCustomConfirm(t("Save elsewhere", "换位置续传"), t("Receive", "接收"), t("Cancel", "取消"), body, respond, u.w)
	d.Resize(fyne.NewSize(min(float32(440), u.w.Canvas().Size().Width-24), 280))
	return d
}

// Called by the receiver worker. Neither the dialog nor window shutdown
// should have to wait for the worker to consume the answer.
func (u *ui) reviewMove(ctx context.Context, plan Receipt) error {
	return u.confirmTransfer(ctx, func(answer func(bool)) *dialog.ConfirmDialog { return u.moveDialog(plan, answer) })
}

func (u *ui) confirmTransfer(ctx context.Context, build func(func(bool)) *dialog.ConfirmDialog) error {
	if err := ctx.Err(); err != nil {
		return err
	}
	answer := make(chan bool, 1)
	var d *dialog.ConfirmDialog // accessed only on the Fyne thread
	fyne.Do(func() {
		if ctx.Err() != nil {
			return
		}
		d = build(func(ok bool) {
			select {
			case answer <- ok:
			default:
			}
		})
		d.Show()
	})
	select {
	case ok := <-answer:
		if !ok {
			return context.Canceled
		}
		return ctx.Err()
	case <-ctx.Done():
		if u.life.Err() == nil {
			fyne.Do(func() {
				if d != nil && u.life.Err() == nil {
					d.Hide()
				}
			})
		}
		return ctx.Err()
	}
}
