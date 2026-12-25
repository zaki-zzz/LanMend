//go:build !cli

package main

import (
	"os"
	"strings"
	"testing"
	"time"

	"fyne.io/fyne/v2"
	"fyne.io/fyne/v2/container"
	"fyne.io/fyne/v2/test"
	"fyne.io/fyne/v2/widget"
)

// Deliver async widget updates on the test goroutine, as the native event loop does.
type sampleDriver struct {
	fyne.Driver
	queue chan func()
}

func (d *sampleDriver) DoFromGoroutine(fn func(), wait bool) {
	if wait {
		d.Driver.DoFromGoroutine(fn, wait)
		return
	}
	d.queue <- fn
}

type sampleApp struct {
	fyne.App
	d *sampleDriver
}

func (a *sampleApp) Driver() fyne.Driver { return a.d }

func TestSampleButton(t *testing.T) {
	dir := t.TempDir()
	for _, key := range []string{"TEMP", "TMP", "TMPDIR"} {
		t.Setenv(key, dir)
	}
	for _, zh := range []bool{false, true} {
		a := test.NewApp()
		d := &sampleDriver{a.Driver(), make(chan func(), 64)}
		a.Preferences().SetBool("zh", zh)
		w, tabs := buildWindow(a)
		w.Show()
		tabs.SelectIndex(3)
		scroll := tabs.Selected().Content.(*fyne.Container).Objects[0].(*container.Scroll)
		elements := scroll.Content.(*fyne.Container).Objects
		buttons := elements[4].(*fyne.Container).Objects
		start, stop := buttons[0].(*widget.Button), buttons[1].(*widget.Button)
		status := elements[6].(*widget.Label)
		fyne.SetCurrentApp(&sampleApp{a, d})
		for _, cancel := range []bool{false, true, false} {
			test.Tap(start)
			if !start.Disabled() || stop.Disabled() {
				t.Fatal("unexpected active controls")
			}
			if cancel {
				test.Tap(stop)
			}
			deadline := time.After(25 * time.Second)
			for start.Disabled() {
				select {
				case fn := <-d.queue:
					fn()
				case <-deadline:
					t.Fatal("test did not finish")
				}
			}
			if !stop.Disabled() || strings.Contains(status.Text, "SHA-256") == cancel {
				t.Fatalf("cancel=%t result %q", cancel, status.Text)
			}
			if cancel && !strings.Contains(status.Text, map[bool]string{true: "已停止", false: "Stopped"}[zh]) {
				t.Fatal(status.Text)
			}
			if files, e := os.ReadDir(dir); e != nil || len(files) != 0 {
				t.Fatalf("temporary files remain: %v %v", files, e)
			}
		}
		fyne.SetCurrentApp(a)
		w.Close()
		a.Quit()
	}
}
