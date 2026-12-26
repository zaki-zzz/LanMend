//go:build !cli

package main

import (
	"path/filepath"
	"strings"
	"testing"

	"fyne.io/fyne/v2"
	"fyne.io/fyne/v2/test"
	"fyne.io/fyne/v2/widget"
)

func TestLayoutOffline(t *testing.T) {
	for _, lang := range []string{"en", "zh"} {
		t.Run(lang, func(t *testing.T) {
			root := t.TempDir()
			for _, key := range []string{"HOME", "XDG_CONFIG_HOME", "APPDATA"} {
				t.Setenv(key, root)
			}
			path := filepath.Join(root, "接收 copy.bin")
			db, err := ledger()
			if err != nil {
				t.Fatal(err)
			}
			defer db.Close()
			// An unlocked receiving row represents a crashed receiver.
			state := "paused"
			if lang == "zh" {
				state = "receiving"
			}
			if _, err = db.Exec("INSERT INTO jobs VALUES(?, ?, 134217728, 268435456)", path, state); err != nil {
				t.Fatal(err)
			}
			a := test.NewApp()
			defer a.Quit()
			a.Preferences().SetBool("zh", lang == "zh")
			u := newRelayUI(a)
			defer u.w.Close()
			u.w.Show()
			c := u.w.Canvas()
			button := func(parent fyne.CanvasObject, label string) *widget.Button {
				t.Helper()
				for _, o := range test.LaidOutObjects(parent) {
					if b, ok := o.(*widget.Button); ok && b.Text == label && b.Visible() {
						at, size, window := a.Driver().AbsolutePositionForObject(b), b.Size(), c.Size()
						if size.Width < b.MinSize().Width || size.Height < b.MinSize().Height || at.X < 0 || at.Y < 0 || at.X+size.Width > window.Width || at.Y+size.Height > window.Height {
							t.Fatalf("%q clipped at %v, size %v, minimum %v, window %v", label, at, size, b.MinSize(), window)
						}
						return b
					}
				}
				t.Fatalf("missing button %q", label)
				return nil
			}
			u.tabs.SelectIndex(2)
			history := u.tabs.Selected().Content
			test.Tap(button(history, u.tr("Refresh", "刷新")))
			test.Tap(button(history, u.tr("Finish offline", "离线补齐")))
			overlay := c.Overlays().Top()
			if overlay == nil || c.Capture().Bounds().Empty() {
				t.Fatal("missing offline dialog")
			}
			hasTarget := false
			for _, o := range test.LaidOutObjects(overlay) {
				if l, ok := o.(*widget.Label); ok && l.Text == path && l.Visible() {
					hasTarget = true
				}
			}
			if !hasTarget {
				t.Fatal("missing original destination in offline dialog")
			}
			if button(overlay, u.tr("Check local data", "检查本地数据")).Disabled() || button(overlay, u.tr("Choose file", "选择文件")).Disabled() || !button(overlay, u.tr("Verify and save", "校验并保存")).Disabled() {
				t.Fatal("must preview before saving")
			}
			test.Tap(button(overlay, u.tr("Close", "关闭")))
			if c.Overlays().Top() != nil || u.tabs.SelectedIndex() != 2 {
				t.Fatal("close must return to history")
			}

			// Drive the same result handler as the worker without timing a goroutine.
			p := u.offlineView(u.life, path)
			u.w.SetContent(p.Container)
			u.w.Resize(fyne.NewSize(540, 345))
			q := offlineReport{Size: 256 << 20, Sum: strings.Repeat("ab", 32), Cached: 128 << 20, Donor: 128 << 20}
			ready := func() {
				t.Helper()
				p.showResult(u, q, nil, false)
				if p.save.Disabled() || p.digest != q.Sum || !strings.Contains(p.sum.Text, q.Sum) || !strings.Contains(p.counts.Text, u.tr("Missing 0 MiB", "还缺 0 MiB")) || !strings.Contains(p.status.Text, u.tr("All blocks found", "已找齐分块")) {
					t.Fatal("complete preview did not enable verified save")
				}
			}
			ready()
			p.file.SetText(filepath.Join(root, "old copy.bin"))
			if !p.save.Disabled() || p.digest != "" || p.counts.Text != "" || p.sum.Text != "" || p.status.Text != "" {
				t.Fatal("changing the selected file must invalidate the preview")
			}
			missing := q
			missing.Donor -= 4 << 20
			missing.Missing = 4 << 20
			for _, saved := range []bool{false, true} {
				ready()
				var err error
				if saved {
					err = errOfflineIncomplete
				}
				p.showResult(u, missing, err, saved)
				if !p.save.Disabled() || p.digest != "" || !strings.Contains(p.counts.Text, u.tr("Missing 4 MiB", "还缺 4 MiB")) || !strings.Contains(p.status.Text, u.tr("checkpoint is intact", "断点已保留")) {
					t.Fatal("a gap must prevent saving and leave a retry available")
				}
			}
			for _, err := range []error{errOfflineChanged, errNoOffline, errOfflineMismatch} {
				ready()
				p.showResult(u, q, err, true)
				if !p.save.Disabled() || p.digest != "" || p.sum.Text != "" || p.counts.Text != "" || p.status.Text != u.problem(err) || p.check.Disabled() || p.browse.Disabled() {
					t.Fatal("failed verification retained stale results or disabled retry", err)
				}
			}
			ready()
			p.showResult(u, q, nil, true)
			if !p.save.Disabled() || !p.check.Disabled() || !p.browse.Disabled() || !p.file.Disabled() || p.digest != "" || !strings.Contains(p.status.Text, u.tr("Saved and verified", "已保存并通过整文件校验")) {
				t.Fatal("completed panel must acknowledge success and prevent repeat saves")
			}
		})
	}
}
