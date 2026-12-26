package main

import (
	"context"
	"errors"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

func TestMoveReviewLimits(t *testing.T) {
	for _, args := range [][]string{{"plan-from", "a"}, {"plan-from", "", "b"}, {"resume-from", "a", "b"}, {"resume-from", "a", "b", "-1"}, {"resume-from", "a", "b", "1.0"}, {"resume-from", "a", "b", "262145"}} {
		if _, err := moveReview(args, nil); err == nil {
			t.Fatal(args)
		}
	}
	cap, err := moveReview([]string{"resume-from", "a", "b", "1"}, nil)
	if err != nil {
		t.Fatal(err)
	}
	for _, n := range []int64{0, 1 << 20, (1 << 20) + 1} {
		err = cap.review(context.Background(), Receipt{Received: n})
		if (err == nil) != (n <= 1<<20) {
			t.Fatal(n, err)
		}
	}
}

func TestMoveUnionAndLateChanges(t *testing.T) {
	base := t.TempDir()
	for _, key := range []string{"HOME", "APPDATA", "XDG_CONFIG_HOME"} {
		t.Setenv(key, base)
	}
	from := filepath.Join(base, "original")
	dest := filepath.Join(base, "new")
	// One block on both sides, one at each side only, a short missing tail.
	data := strings.Repeat("a", block) + strings.Repeat("b", block) + strings.Repeat("c", block) + "tail"
	input := filepath.Join(base, "sample")
	if err := os.WriteFile(input, []byte(data), 0600); err != nil {
		t.Fatal(err)
	}
	sum := digest([]byte(data))
	db, err := ledger()
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close()
	if _, err = db.Exec("CREATE TABLE staging(path TEXT,hash TEXT,nonce TEXT,PRIMARY KEY(path,hash))"); err != nil {
		t.Fatal(err)
	}
	add := func(p, nonce string, indices ...int) {
		t.Helper()
		if _, e := db.Exec("INSERT INTO staging VALUES(?,?,?)", p, sum, nonce); e != nil {
			t.Fatal(e)
		}
		dir := filepath.Join(base, ".relay-"+nonce)
		if err := os.Mkdir(dir, 0700); err != nil {
			t.Fatal(err)
		}
		for _, i := range indices {
			if err := os.WriteFile(filepath.Join(dir, string(rune('0'+i))), []byte(data[i*block:(i+1)*block]), 0600); err != nil {
				t.Fatal(err)
			}
		}
	}
	add(from, "original", 0, 1)
	add(dest, "new", 1, 2)
	ctx, cancel := context.WithTimeout(context.Background(), 40*time.Second)
	defer cancel()
	ch := make(chan string, 1)
	go func() { offer(ctx, input, "127.0.0.1:0", func(code string) { ch <- code }) }()
	var code string
	select {
	case code = <-ch:
	case <-ctx.Done():
		t.Fatal(ctx.Err())
	}
	run := func(source, target string, rev func(context.Context, Receipt) error) (Receipt, error) {
		return transferWith(ctx, code, target, func(int64, int64) {}, receiveOptions{from: source, review: rev})
	}
	unexpected := func(context.Context, Receipt) error { t.Fatal("unexpected prompt"); return nil }
	if _, err = run(from, from, unexpected); !errors.Is(err, errSameDestination) {
		t.Fatal(err)
	}
	if _, err = run(from, input, unexpected); err == nil {
		t.Fatal("replaced existing file")
	}
	if _, err = run(from+"missing", dest, unexpected); !errors.Is(err, errNoCheckpoint) {
		t.Fatal(err)
	}
	add(from+"empty", "empty")
	if _, err = run(from+"empty", dest+"empty", unexpected); !errors.Is(err, errNoReuse) {
		t.Fatal(err)
	}
	review := func(_ context.Context, q Receipt) error {
		if q.Sum != sum || q.Received != 4 || q.Reused != 3*block {
			t.Fatal(q)
		}
		for _, p := range []string{from, dest} {
			if l, e := lockJob(p); e == nil {
				l.Close()
				t.Fatal("missing lock")
			}
		}
		return context.Canceled
	}
	if _, err = run(from, dest, review); !errors.Is(err, context.Canceled) {
		t.Fatal(err)
	}
	if items, err := history(); err != nil || len(items) != 0 {
		t.Fatal(items, err)
	}
	// Lose a reviewed block. Even an otherwise working sender must not replace it.
	old := filepath.Join(base, ".relay-original", "0")
	r, err := run(from, dest, func(_ context.Context, q Receipt) error {
		if q.Received != 4 {
			t.Fatal(q)
		}
		return os.WriteFile(old, []byte("changed"), 0600)
	})
	if !errors.Is(err, errCacheChanged) || r.Received > 4 {
		t.Fatal(r, err)
	}
	if _, e := os.Stat(dest); !os.IsNotExist(e) {
		t.Fatal("published after failure")
	}
	if err := os.WriteFile(old, []byte(data[:block]), 0600); err != nil {
		t.Fatal(err)
	}
	var approved Receipt
	r, err = run(from, dest, func(_ context.Context, q Receipt) error { approved = q; return nil })
	if err != nil || r != approved || r.Sum != sum || r.Received > 4 {
		t.Fatal(r, approved, err)
	}
	if got, e := os.ReadFile(dest); e != nil || string(got) != data {
		t.Fatal("bad content", e)
	}
	if got, e := os.ReadFile(old); e != nil || string(got) != data[:block] {
		t.Fatal("old data modified", e)
	}
}
