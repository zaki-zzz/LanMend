package main

import (
	"context"
	"errors"
	"os"
	"path/filepath"
	"testing"
)

func TestReuseAcrossVersions(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "sample.bin")
	db, err := ledgerAt(t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close()
	if _, err := db.Exec("CREATE TABLE staging (path TEXT, hash TEXT, nonce TEXT, PRIMARY KEY(path,hash))"); err != nil {
		t.Fatal(err)
	}
	for _, r := range []struct{ filename, version, name string }{
		{path, "old", "kept"}, {path, "active", "now"}, {path + "-else", "unrelated", "other"},
		{path, "bad", "../invalid"}, {path, "missing", "gone"},
	} {
		if _, err := db.Exec("INSERT INTO staging VALUES (?,?,?)", r.filename, r.version, r.name); err != nil {
			t.Fatal(err)
		}
	}
	for _, name := range []string{"kept", "now", "other"} {
		if err := os.Mkdir(filepath.Join(dir, ".relay-"+name), 0700); err != nil {
			t.Fatal(err)
		}
	}
	ctx := context.Background()
	prev, err := findPrevious(ctx, db, path, "active")
	if err != nil {
		t.Fatal(err)
	}
	defer prev.close()
	if len(prev) != 1 {
		t.Fatalf("found %d candidates", len(prev))
	}
	data := []byte("saved block")
	old := filepath.Join(dir, ".relay-kept", "2")
	dest := filepath.Join(dir, ".relay-now", "2")
	if err := os.WriteFile(old, data, 0600); err != nil {
		t.Fatal(err)
	}
	netCalls := 0
	load := func() ([]byte, error) { netCalls++; return data, nil }
	// Even a correct old block is ignored when opt-in is absent.
	if used, err := fetchVersion(ctx, nil, dest, int64(len(data)), digest(data), load); err != nil || used || netCalls != 1 {
		t.Fatal(used, err, netCalls)
	}
	if err := os.Remove(dest); err != nil {
		t.Fatal(err)
	}
	if used, err := fetchVersion(ctx, prev, dest, int64(len(data)), digest(data), load); err != nil || !used || netCalls != 1 {
		t.Fatal(used, err, netCalls)
	}
	if err := os.WriteFile(dest, []byte("damaged"), 0600); err != nil {
		t.Fatal(err)
	}
	if got, err := os.ReadFile(old); err != nil || string(got) != string(data) {
		t.Fatal("old bytes modified", err)
	}
	if used, err := fetchVersion(ctx, prev, dest, int64(len(data)), digest(data), load); err != nil || !used || netCalls != 1 {
		t.Fatal("failed to repair current version from old bytes", used, err, netCalls)
	}
	for _, wrong := range [][]byte{[]byte("wrong block"), data[:4], append(data, '!')} {
		if err := os.Remove(dest); err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile(old, wrong, 0600); err != nil {
			t.Fatal(err)
		}
		before := netCalls
		if used, err := fetchVersion(ctx, prev, dest, int64(len(data)), digest(data), load); err != nil || used || netCalls != before+1 {
			t.Fatal(used, err, netCalls)
		}
		if got, err := os.ReadFile(old); err != nil || string(got) != string(wrong) {
			t.Fatal("changed rejected candidate", err)
		}
	}
	if err := os.Remove(dest); err != nil {
		t.Fatal(err)
	}
	stopped, cancel := context.WithCancel(ctx)
	cancel()
	if _, err := fetchVersion(stopped, prev, dest, int64(len(data)), digest(data), load); !errors.Is(err, context.Canceled) {
		t.Fatal(err)
	}
	if _, err := os.Stat(dest); !os.IsNotExist(err) {
		t.Fatal("cancelled call left a file")
	}
}

func TestPreviousSkipsLinkedBlocks(t *testing.T) {
	dir := t.TempDir()
	root, err := os.OpenRoot(dir)
	if err != nil {
		t.Fatal(err)
	}
	defer root.Close()
	file := filepath.Join(dir, "0")
	data := []byte("content")
	if err := os.WriteFile(file, data, 0600); err != nil {
		t.Fatal(err)
	}
	if err := os.Link(file, filepath.Join(dir, "1")); err == nil {
		if oldBlock(root, "1", int64(len(data)), digest(data)) != nil {
			t.Fatal("shared file used")
		}
	}
	if err := os.Symlink(file, filepath.Join(dir, "2")); err == nil {
		if oldBlock(root, "2", int64(len(data)), digest(data)) != nil {
			t.Fatal("symbolic link used")
		}
	}
}
