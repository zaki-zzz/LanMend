package main

import (
	"archive/zip"
	"bytes"
	"context"
	"encoding/json"
	"io"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestPortableFolder(t *testing.T) {
	root := t.TempDir()
	if e := os.Mkdir(filepath.Join(root, "empty"), 0700); e != nil {
		t.Fatal(e)
	}
	name := filepath.Join(root, "数据.txt")
	if e := os.WriteFile(name, []byte("hello"), 0600); e != nil {
		t.Fatal(e)
	}
	var first, second bytes.Buffer
	for _, dst := range []*bytes.Buffer{&first, &second} {
		if e := packFolder(context.Background(), root, dst); e != nil {
			t.Fatal(e)
		}
	}
	if !bytes.Equal(first.Bytes(), second.Bytes()) {
		t.Fatal("unstable zip")
	}
	z, e := zip.NewReader(bytes.NewReader(first.Bytes()), int64(first.Len()))
	if e != nil {
		t.Fatal(e)
	}
	if len(z.File) != 2 || z.File[0].Name != "empty/" || z.File[1].Name != "数据.txt" {
		t.Fatal("names")
	}
	f, e := z.File[1].Open()
	if e != nil {
		t.Fatal(e)
	}
	defer f.Close()
	b, e := io.ReadAll(f)
	if e != nil || string(b) != "hello" {
		t.Fatal("incorrect content")
	}
	if e = os.Symlink(name, filepath.Join(root, "alias")); e == nil {
		if packFolder(context.Background(), root, io.Discard) == nil {
			t.Fatal("followed a symbolic link")
		}
	}
}
func TestPrivateDiagnostics(t *testing.T) {
	root := t.TempDir()
	for _, mode := range []string{"doctor", "benchmark"} {
		var buf bytes.Buffer
		if e := diagnostics(context.Background(), []string{mode, "--json", root}, &buf); e != nil {
			t.Fatal(e)
		}
		if !json.Valid(buf.Bytes()) || strings.Contains(buf.String(), "127.0.") || strings.Contains(buf.String(), filepath.Base(root)) || strings.Contains(buf.String(), "#") {
			t.Fatal(buf.String())
		}
	}
	children, e := os.ReadDir(root)
	if e != nil || len(children) != 0 {
		t.Fatal("retained diagnostic files")
	}
}
func TestHistoryAfterCrash(t *testing.T) {
	dir := t.TempDir()
	for _, key := range []string{"HOME", "XDG_CONFIG_HOME", "APPDATA"} {
		t.Setenv(key, dir)
	}
	db, e := ledger()
	if e != nil {
		t.Fatal(e)
	}
	path := filepath.Join(dir, "out")
	_, e = db.Exec("INSERT INTO jobs VALUES(?,'receiving',12,45)", path)
	db.Close()
	if e != nil {
		t.Fatal(e)
	}
	items, e := history()
	if e != nil || len(items) != 1 || items[0].State != "interrupted" {
		t.Fatal(e, items)
	}
}
