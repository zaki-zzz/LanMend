package main

import (
	"context"
	"errors"
	"io"
	"os"
	"path/filepath"
	"strings"
	"syscall"
	"testing"
	"time"
)

func TestTransfer(t *testing.T) {
	dir := t.TempDir()
	for _, key := range []string{"HOME", "XDG_CONFIG_HOME", "APPDATA"} {
		t.Setenv(key, dir)
	}
	input := filepath.Join(dir, "src")
	data := []byte(strings.Repeat("abc", 1500000))
	if e := os.WriteFile(input, data, 0600); e != nil {
		t.Fatal(e)
	}
	ctx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
	defer cancel()
	invited := make(chan string, 1)
	go func() { offer(ctx, input, "127.0.0.1:0", func(v string) { invited <- v }) }()
	var code string
	select {
	case code = <-invited:
	case <-ctx.Done():
		t.Fatal("timeout")
	}
	dest := filepath.Join(dir, "dst")
	run := func(c string) error { _, e := receive(ctx, c, dest, func(d, n int64) {}); return e }
	a := strings.Split(code, "#")
	if run(a[0]+"#"+strings.Repeat("0", 64)+"#"+a[2]) == nil || run(code+"bad") == nil {
		t.Fatal("accepted invalid invitation")
	}
	if e := run(code); e != nil {
		t.Fatal(e)
	}
	if e := run(code); e == nil {
		t.Fatal("overwrote destination")
	}
	b, e := os.ReadFile(dest)
	if e != nil || digest(data) != digest(b) {
		t.Fatal("wrong content")
	}
	if e = os.Remove(dest); e != nil {
		t.Fatal(e)
	}
	if e = os.WriteFile(input, []byte("changed"), 0600); e == nil && run(code) == nil {
		t.Fatal("accepted changed source")
	}
	if _, e = os.Stat(dest); !os.IsNotExist(e) {
		t.Fatal("unexpected file")
	}
}

type failingStorage string

func (s failingStorage) Write(b []byte) (int, error) {
	switch s {
	case "full":
		return len(b) / 2, syscall.ENOSPC
	case "short":
		return 0, nil
	}
	return len(b), nil
}
func (s failingStorage) Sync() error { return syscall.ENOSPC }
func TestStorageFaults(t *testing.T) {
	for mode, want := range map[failingStorage]error{"full": syscall.ENOSPC, "short": io.ErrShortWrite, "flush": syscall.ENOSPC} {
		if e := persist(mode, []byte("partial")); !errors.Is(e, want) {
			t.Fatalf("%s: %v", mode, e)
		}
	}
}
