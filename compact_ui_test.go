//go:build !cli

package main

import (
	"context"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"fyne.io/fyne/v2"
	"fyne.io/fyne/v2/test"
	"fyne.io/fyne/v2/widget"
)

func compactUIInvitation(t *testing.T, src string) string {
	t.Helper()
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	invitation := make(chan string, 1)
	done := make(chan error, 1)
	go func() { done <- offer(ctx, src, "127.0.0.1:0", func(code string) { invitation <- code }) }()
	select {
	case code := <-invitation:
		t.Cleanup(func() { cancel(); <-done })
		return code
	case err := <-done:
		cancel()
		t.Fatal(err)
	case <-ctx.Done():
		cancel()
		t.Fatal(ctx.Err())
	}
	return ""
}

func TestLayoutCompactReceive(t *testing.T) {
	for _, zh := range []bool{false, true} {
		t.Run(fmt.Sprint(zh), func(t *testing.T) {
			root := t.TempDir()
			for _, k := range []string{"HOME", "APPDATA", "XDG_CONFIG_HOME"} {
				t.Setenv(k, root)
			}
			src, path := filepath.Join(root, "source"), filepath.Join(root, "sample.bin")
			const data = "first block"
			if err := os.WriteFile(src, []byte(data), 0600); err != nil {
				t.Fatal(err)
			}
			// Pause a real compact receive after its last block but before publication.
			ctx, pause := context.WithCancel(context.Background())
			defer pause()
			_, err := transferWith(ctx, compactUIInvitation(t, src), path, func(int64, int64) { pause() }, receiveOptions{compact: true})
			if !errors.Is(err, context.Canceled) {
				t.Fatalf("expected paused checkpoint, got %v", err)
			}

			a := test.NewApp()
			defer a.Quit()
			a.Preferences().SetBool("zh", zh)
			u := newRelayUI(a)
			defer u.w.Close()
			u.w.Show()
			u.tabs.SelectIndex(1)

			findCheck := func(s string) *widget.Check {
				t.Helper()
				for _, o := range test.LaidOutObjects(u.tabs.Selected().Content) {
					if c, ok := o.(*widget.Check); ok && c.Visible() && strings.HasPrefix(c.Text, s) {
						pos := a.Driver().AbsolutePositionForObject(c)
						if c.Size().Width < c.MinSize().Width || pos.X < 0 || pos.Y < 0 || pos.X+c.Size().Width > u.w.Canvas().Size().Width || pos.Y+c.Size().Height > u.w.Canvas().Size().Height {
							t.Fatalf("clipped option %q", s)
						}
						return c
					}
				}
				return nil
			}
			button := func(s string) *widget.Button {
				for _, o := range test.LaidOutObjects(u.tabs.Selected().Content) {
					if b, ok := o.(*widget.Button); ok && b.Visible() && b.Text == s {
						return b
					}
				}
				return nil
			}
			compactName := u.tr("Compact receive", "单文件断点接收")
			compact := findCheck(compactName)
			trial := findCheck(u.tr("Trial only", "仅试用"))
			previous := findCheck(u.tr("Reuse matching", "复用旧版本"))
			copies := button(u.tr("Local copies (0)", "本地副本（0）"))
			if compact == nil || trial == nil || previous == nil || copies == nil || compact.Checked || compact.Disabled() {
				t.Fatal("expected explicit opt-in on a clean receiver")
			}
			// Fyne draws the native focus outline on keyboard focus.
			cv := u.w.Canvas()
			cv.Unfocus()
			before := cv.Capture()
			cv.Focus(compact)
			after := cv.Capture()
			pos := a.Driver().AbsolutePositionForObject(compact)
			visible := false
			for y := int(pos.Y * cv.Scale()); y < int((pos.Y+compact.Size().Height)*cv.Scale()) && !visible; y++ {
				for x := int(pos.X * cv.Scale()); x < int((pos.X+compact.Size().Width)*cv.Scale()); x++ {
					if before.At(x, y) != after.At(x, y) {
						visible = true
						break
					}
				}
			}
			if !visible {
				t.Fatal("missing visible keyboard focus change on compact choice")
			}
			if cv.Focused() != compact {
				t.Fatal("compact choice cannot receive keyboard focus")
			}
			compact.TypedRune(' ')
			if !compact.Checked || !u.state.compact {
				t.Fatal("space did not select compact receive")
			}
			compact.TypedRune(' ')
			cv.Unfocus()
			for _, other := range []*widget.Check{trial, previous} {
				test.Tap(other)
				if !compact.Disabled() || compact.Checked {
					t.Fatal("compact conflicts with an active mode")
				}
				test.Tap(other)
			}
			test.Tap(compact)
			if !u.state.compact || !trial.Disabled() || !previous.Disabled() || !copies.Disabled() {
				t.Fatal("conflicting actions still available")
			}
			test.Tap(compact)
			if trial.Disabled() || previous.Disabled() || copies.Disabled() {
				t.Fatal("ordinary modes did not return")
			}
			for e, want := range map[error]string{
				errUseRegular:     u.tr("Clear Compact receive", "取消勾选"),
				errUseCompact:     u.tr("Select Compact receive", "请勾选"),
				errCompactVersion: u.tr("another file", "当前文件不符"),
				errCompactChanged: u.tr("missing", "已丢失"),
			} {
				if msg := u.problem(fmt.Errorf("receive: %w", e)); !strings.Contains(msg, want) {
					t.Fatalf("missing mode help %q", msg)
				}
			}
			u.tabs.SelectIndex(2)
			test.Tap(button(u.tr("Refresh", "刷新")))
			if button(u.tr("Save elsewhere", "换位置续传")) != nil || button(u.tr("Finish offline", "离线补齐")) != nil {
				t.Fatal("compact history offered a block-only mode")
			}
			resume := button(u.tr("Resume", "继续"))
			if resume == nil || resume.Disabled() {
				t.Fatal("compact resume unavailable")
			}
			test.Tap(resume)
			if u.state.out != path || !u.state.compact || !compact.Checked || u.state.invite != "" || u.tabs.SelectedIndex() != 1 || !copies.Disabled() {
				t.Fatal("compact history did not restore receiver")
			}
			test.Tap(u.lang)
			switched := findCheck(u.tr("Compact receive", "单文件断点接收"))
			if switched == nil || !switched.Checked || !u.state.compact || u.state.out != path {
				t.Fatal("language change lost the compact checkpoint")
			}
			// Send a fresh invitation through the same action a regular receive uses.
			driver := &sampleDriver{a.Driver(), make(chan func(), 64)}
			fyne.SetCurrentApp(&sampleApp{a, driver})
			defer fyne.SetCurrentApp(a)
			for _, o := range test.LaidOutObjects(u.tabs.Selected().Content) {
				if input, ok := o.(*widget.Entry); ok && input.Password {
					input.SetText(compactUIInvitation(t, src))
				}
			}
			start := button(u.tr("Receive / resume", "接收或继续"))
			if start == nil || u.state.invite == "" {
				t.Fatal("missing ordinary receive controls")
			}
			test.Tap(start)
			if !switched.Disabled() || !start.Disabled() {
				t.Fatal("mode controls active during transfer")
			}
			timeout := time.After(15 * time.Second)
			for start.Disabled() {
				select {
				case f := <-driver.queue:
					f()
				case <-timeout:
					t.Fatal("UI resume timed out")
				}
			}
			if got, err := os.ReadFile(path); err != nil || string(got) != data || u.state.invite != "" {
				t.Fatalf("wrong output or unconsumed invitation, file error = %v", err)
			}
			reused := false
			for _, o := range test.LaidOutObjects(u.tabs.Selected().Content) {
				if label, ok := o.(*widget.Label); ok && strings.Contains(label.Text, u.tr("received 0 bytes", "新接收 0 字节")) {
					reused = true
				}
			}
			if !reused {
				t.Fatal("UI did not report zero new file bytes")
			}
			u.selectDestination("", path)
			if u.state.compact || switched.Visible() {
				t.Fatal("compact leaked into a move")
			}
			u.selectDestination(path, "")
			if u.state.compact || switched.Checked || !switched.Visible() {
				t.Fatal("ordinary resume retained compact mode")
			}
			u.state.seeds = []string{"copy.bin"}
			u.render(1)
			if findCheck(u.tr("Compact receive", "单文件断点接收")) != nil {
				t.Fatal("compact offered with a local copy")
			}
		})
	}
}
