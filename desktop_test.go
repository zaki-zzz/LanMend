//go:build !cli

package main

import (
	"fyne.io/fyne/v2/test"
	"testing"
)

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
