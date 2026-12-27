//go:build !cli

package main

import (
	"context"
	"path/filepath"
	"testing"

	"fyne.io/fyne/v2/test"
	"fyne.io/fyne/v2/widget"
)

func TestLayoutMoveCheckpoint(t *testing.T) {
	for _, state := range []string{"paused", "receiving"} {
		t.Run(state, func(t *testing.T) { checkMoveCheckpoint(t, state) })
	}
}

func checkMoveCheckpoint(t *testing.T, state string) {
	root := t.TempDir()
	for _, key := range []string{"HOME", "APPDATA", "XDG_CONFIG_HOME"} {
		t.Setenv(key, root)
	}
	old := filepath.Join(root, "接收 A", "trial 1.bin")
	next := filepath.Join(root, "接收 B", "renamed.bin")
	db, err := ledger()
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close()
	// An unlocked "receiving" row is how an interrupted transfer appears after restart.
	if _, err = db.Exec("INSERT INTO jobs VALUES (?, ?, 12, 29)", old, state); err != nil {
		t.Fatal(err)
	}

	a := test.NewApp()
	defer a.Quit()
	u := newRelayUI(a)
	defer u.w.Close()
	if u.w.Title() != "LanMend" {
		t.Fatalf("unexpected title %q", u.w.Title())
	}
	u.w.Show()
	tap := func(label string) {
		t.Helper()
		for _, o := range test.LaidOutObjects(u.tabs.Selected().Content) {
			if b, ok := o.(*widget.Button); ok && b.Text == label && b.Visible() {
				test.Tap(b)
				return
			}
		}
		t.Fatalf("missing action %q", label)
	}
	u.tabs.SelectIndex(2)
	tap("Refresh")
	tap("Save elsewhere")
	if u.tabs.SelectedIndex() != 1 || u.state.from != old || u.state.out != "" || u.state.invite != "" {
		t.Fatal("move must clear the destination and invitation")
	}
	if saveName(u.state.from, false) != "trial 1.bin" {
		t.Fatal("folder picker must preserve the original name")
	}
	path, ok := u.w.Canvas().Focused().(*widget.Entry)
	if !ok || path.Password {
		t.Fatal("destination entry should be focused")
	}
	path.SetText(next)
	for _, o := range test.LaidOutObjects(u.tabs.Selected().Content) {
		if input, ok := o.(*widget.Entry); ok && input.Password {
			input.SetText("test invitation")
		}
	}
	path.Disable()
	u.selectDestination(old, "")
	path.Enable()
	test.Tap(u.lang)
	if !u.zh || u.state.from != old || u.state.out != next || u.state.invite != "test invitation" || u.tabs.SelectedIndex() != 1 {
		t.Fatal("an active transfer or language change displaced the selected checkpoint")
	}
	for _, accept := range []bool{false, true} {
		var called, approved bool
		d := u.moveDialog(Receipt{Reused: 12, Received: 17}, func(answer bool) { called, approved = true, answer })
		d.Show()
		if accept {
			d.Confirm()
		} else {
			d.Dismiss()
		}
		if !called || approved != accept || u.state.from != old || u.state.out != next {
			t.Fatal("review must retain the move selection")
		}
	}
	tap("退出换位置续传")
	if u.state.from != "" || u.state.out != "" || u.state.invite != "" {
		t.Fatal("exit must also clear the target and invitation")
	}
	u.tabs.SelectIndex(2)
	tap("刷新")
	tap("换位置续传")
	u.tabs.SelectIndex(2)
	tap("继续")
	if u.state.from != "" || u.state.out != old || u.state.invite != "" {
		t.Fatal("regular resume must reset move mode")
	}
	ctx, cancel := context.WithCancel(u.life)
	cancel()
	if err := u.reviewMove(ctx, Receipt{}); err != context.Canceled {
		t.Fatal("a stopped transfer cannot approve the plan", err)
	}
}

func TestLayout(t *testing.T) {
	for _, zh := range []bool{false, true} {
		checkLayout(t, zh)
	}
}
func checkLayout(t *testing.T, zh bool) {
	a := test.NewApp()
	defer a.Quit()
	a.Preferences().SetBool("zh", zh)
	w, tabs := buildWindow(a)
	defer w.Close()
	w.Show()
	if len(tabs.Items) != 4 {
		t.Fatal("missing transfer view")
	}
	labels := []string{"Send", "Receive", "History", "Try locally"}
	if zh {
		labels = []string{"发送", "接收", "历史", "单机试跑"}
	}
	for i, label := range labels {
		tabs.SelectIndex(i)
		if tabs.Selected().Text != label {
			t.Fatal("view switch")
		}
		if w.Canvas().Capture().Bounds().Empty() {
			t.Fatal("empty canvas")
		}
	}
}
