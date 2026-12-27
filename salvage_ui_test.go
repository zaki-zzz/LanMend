//go:build !cli

package main

import (
	"fmt"
	"strings"
	"testing"

	"fyne.io/fyne/v2"
	"fyne.io/fyne/v2/test"
	"fyne.io/fyne/v2/widget"
)

func TestLayoutSeedRecovery(t *testing.T) {
	for _, zh := range []bool{false, true} {
		t.Run(fmt.Sprint(zh), func(t *testing.T) {
			a := test.NewApp()
			defer a.Quit()
			a.Preferences().SetBool("zh", zh)
			u := newRelayUI(a)
			defer u.w.Close()
			u.w.Resize(fyne.NewSize(760, 540))
			u.w.Show()
			u.state.seeds = []string{"old image.iso", "second copy.iso"}
			u.render(1)
			canvas := u.w.Canvas()
			button := func(parent fyne.CanvasObject, text string) *widget.Button {
				t.Helper()
				for _, obj := range test.LaidOutObjects(parent) {
					if b, ok := obj.(*widget.Button); ok && b.Visible() && b.Text == text {
						pos := a.Driver().AbsolutePositionForObject(b)
						if b.Size().Width < b.MinSize().Width || pos.X < 0 || pos.Y < 0 ||
							pos.X+b.Size().Width > canvas.Size().Width || pos.Y+b.Size().Height > canvas.Size().Height {
							t.Fatalf("clipped %q at %v size %v", text, pos, b.Size())
						}
						return b
					}
				}
				t.Fatalf("missing %s", text)
				return nil
			}
			panel := u.tabs.Selected().Content
			button(panel, u.tr("Review recovery", "核对抢救方案"))
			open := button(panel, u.tr("Local copies (2)", "本地副本（2）"))
			test.Tap(open)
			overlay := canvas.Overlays().Top()
			if overlay == nil {
				t.Fatal("no picker")
			}
			test.Tap(button(overlay, u.tr("Remove", "移除")))
			test.Tap(button(overlay, u.tr("Cancel", "取消")))
			if len(u.state.seeds) != 2 {
				t.Fatal("cancel changed sources")
			}
			test.Tap(open)
			overlay = canvas.Overlays().Top()
			test.Tap(button(overlay, u.tr("Remove", "移除")))
			test.Tap(button(overlay, u.tr("Apply", "应用")))
			if len(u.state.seeds) != 1 || u.state.seeds[0] != "second copy.iso" {
				t.Fatal("wrong selected copy")
			}
			button(panel, u.tr("Local copies (1)", "本地副本（1）"))
			accepted := true
			selection := &seedSelection{paths: u.state.seeds, quote: seedQuote{
				Receipt: Receipt{Sum: strings.Repeat("3", 64), Reused: 999, Received: 1234},
				Copies:  []int64{990}, Checkpoint: 9, MapBytes: 36,
			}}
			d := u.seedDialog(selection, func(ok bool) { accepted = ok })
			d.Show()
			overlay = canvas.Overlays().Top()
			if overlay == nil || canvas.Capture().Bounds().Empty() {
				t.Fatal("no quote frame")
			}
			text := map[string]bool{}
			for _, o := range test.LaidOutObjects(overlay) {
				if l, ok := o.(*widget.Label); ok && l.Visible() {
					text[l.Text] = true
				}
			}
			for _, s := range []string{"999 B", "1234 B", "990 B", "9 B", "36 B", "1   second copy.iso"} {
				if !text[s] {
					t.Fatalf("missing recovery value %q", s)
				}
			}
			button(overlay, u.tr("Receive", "接收"))
			test.Tap(button(overlay, u.tr("Cancel", "取消")))
			if accepted {
				t.Fatal("cancel approved quote")
			}
			u.selectDestination("other.bin", "")
			if len(u.state.seeds) != 0 {
				t.Fatal("copies leaked across jobs")
			}
			button(panel, u.tr("Local copies (0)", "本地副本（0）"))
		})
	}
}
