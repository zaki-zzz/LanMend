//go:build !cli

package main

import (
	"context"
	"errors"
	"fmt"

	"fyne.io/fyne/v2"
	"fyne.io/fyne/v2/container"
	"fyne.io/fyne/v2/theme"
	"fyne.io/fyne/v2/widget"
)

func (u *ui) sampleResult(r sampleReport, err error) string {
	t := u.tr
	switch {
	case errors.Is(err, errSampleCleanup):
		return t("Temporary files may remain. Check free space in the system temporary folder.", "可能残留临时文件。请检查系统临时目录的可用空间。")
	case errors.Is(err, context.Canceled):
		return t("Stopped. Temporary files removed.", "已停止，临时文件已删除。")
	case err != nil || !r.Verified || r.Reused <= 0 || r.Received <= 0 || r.Size != 64<<20 || r.Reused+r.Received != r.Size:
		return t("Check incomplete. Keep at least 256 MiB free in temporary storage and check local permissions. Keep OS protections on.", "试跑未完成。请为临时目录预留至少 256 MiB 空间，并检查本地权限。请保留系统防护。")
	default:
		return fmt.Sprintf(t("Verified 64 MiB  ·  SHA-256\nReused %d MiB from disk. Received %d MiB after reconnecting.\nTemporary files removed.", "已校验 64 MiB  ·  SHA-256\n从本机复用 %d MiB，重新连接后接收 %d MiB。\n临时文件已删除。"), r.Reused>>20, r.Received>>20)
	}
}

func (u *ui) rehearsal() fyne.CanvasObject {
	t := u.tr
	title := widget.NewLabelWithStyle(t("Resume on one computer", "在一台电脑上体验断点续传"), fyne.TextAlignLeading, fyne.TextStyle{Bold: true})
	intro := note(t("Create a disposable 64 MiB sample, interrupt its transfer near halfway, then reconnect and check the file. No invitation or personal file needed.", "自动创建 64 MiB 临时样本，在传输过半时中断，再重新连接并校验。无需邀请或个人文件。"))
	scope := note(t("Only this computer is involved. This checks local recovery. To test your network, use Send and Receive on two computers.", "仅在本机试跑，验证本地恢复能力。要验证局域网传输，请在两台电脑上使用发送和接收。"))
	status := note(t("Keep the app open and allow 256 MiB of free temporary space. No results are uploaded.", "保持应用开启，为临时目录预留 256 MiB 空间。结果不会上传。"))
	bar := widget.NewProgressBar()
	bar.Max = 5
	phases := []string{
		t("Creating a temporary sample…", "正在生成临时样本…"),
		t("Transferring and interrupting…", "正在传输并模拟中断…"),
		t("Reconnecting and checking saved blocks…", "正在重新连接并检查已保存的分块…"),
		t("Verifying the completed file…", "正在校验完整文件…"),
	}
	var cancel context.CancelFunc
	start := widget.NewButtonWithIcon(t("Run local test", "开始单机试跑"), theme.MediaPlayIcon(), nil)
	start.Importance = widget.HighImportance
	stop := widget.NewButton(t("Stop", "停止"), nil)
	stop.Disable()
	stop.OnTapped = func() {
		if cancel != nil {
			stop.Disable()
			status.SetText(t("Stopping and cleaning up…", "正在停止并清理…"))
			cancel()
		}
	}
	start.OnTapped = func() {
		if cancel != nil || u.life.Err() != nil {
			return
		}
		ctx, end := context.WithCancel(u.life)
		cancel = end
		closing := false
		u.w.SetCloseIntercept(func() {
			closing = true
			stop.OnTapped()
		})
		u.active++
		u.lang.Disable()
		start.Disable()
		stop.Enable()
		bar.SetValue(0)
		go func() {
			r, err := runSample(ctx, "", func(step samplePhase) {
				fyne.Do(func() {
					if ctx.Err() == nil {
						bar.SetValue(float64(step) + 1)
						status.SetText(phases[step])
					}
				})
			})
			fyne.Do(func() {
				defer end()
				if u.life.Err() != nil {
					return
				}
				cancel = nil
				u.w.SetCloseIntercept(nil)
				if closing {
					u.w.Close()
					return
				}
				u.active--
				if u.active == 0 {
					u.lang.Enable()
				}
				stop.Disable()
				start.SetText(t("Run again", "再次试跑"))
				start.Enable()
				if ctx.Err() != nil && err != nil && !errors.Is(err, errSampleCleanup) {
					err = ctx.Err()
				}
				status.SetText(u.sampleResult(r, err))
				if err == nil && r.Verified {
					bar.SetValue(bar.Max)
				} else {
					bar.SetValue(0)
				}
			})
		}()
	}
	return container.NewPadded(container.NewVScroll(container.NewVBox(title, intro, scope,
		widget.NewSeparator(), container.NewGridWithColumns(2, start, stop), bar, status)))
}
