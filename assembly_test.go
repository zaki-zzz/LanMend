package main

import (
	"database/sql"
	"os"
	"path/filepath"
	"runtime"
	"testing"
)

func scratch(t *testing.T, db *sql.DB, dir, nonce string) *assemblyFile {
	t.Helper()
	f, e := startAssembly(db, dir, nonce)
	if e != nil {
		t.Fatal(e)
	}
	if assemblyID(f.File) == "" {
		t.Fatal("missing local file identity")
	}
	if _, e = f.WriteString("partial"); e != nil {
		t.Fatal(e)
	}
	return f
}

func TestAssemblyReplacedBeforeFinish(t *testing.T) {
	dir := t.TempDir()
	db, err := ledgerAt(t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close()
	tmp := scratch(t, db, dir, "a")
	tmp.Close()
	if err = os.Rename(tmp.Name(), tmp.Name()+".old"); err != nil {
		t.Fatal(err)
	}
	if err = os.WriteFile(tmp.Name(), []byte("preserve"), 0600); err != nil {
		t.Fatal(err)
	}
	if tmp.unchanged() {
		t.Fatal("replacement accepted")
	}
	finishAssembly(db, tmp, "a")
	if b, e := os.ReadFile(tmp.Name()); e != nil || string(b) != "preserve" {
		t.Fatal("replacement removed")
	}
}

func TestReclaimOnlyRegisteredAssembly(t *testing.T) {
	for _, kind := range []string{"owned", "missing", "replacement", "hardlink", "symlink", "directory", "other version", "unregistered", "outside", "empty ID"} {
		t.Run(kind, func(t *testing.T) {
			dir := t.TempDir()
			db, err := ledgerAt(t.TempDir())
			if err != nil {
				t.Fatal(err)
			}
			defer db.Close()
			f := scratch(t, db, dir, "a")
			path := f.Name()
			id := assemblyID(f.File)
			if err = f.Close(); err != nil {
				t.Fatal(err)
			} // interrupted, deliberately skip finish
			other := filepath.Join(dir, "assemble-legacy")
			if err = os.WriteFile(other, []byte("legacy"), 0600); err != nil {
				t.Fatal(err)
			}
			nonce := "a"
			switch kind {
			case "missing":
				err = os.Remove(path)
			case "replacement", "directory", "symlink":
				if err = os.Rename(path, path+".old"); err != nil {
					t.Fatal(err)
				}
				switch kind {
				case "replacement":
					err = os.WriteFile(path, []byte("unrelated"), 0600)
				case "directory":
					err = os.Mkdir(path, 0700)
				case "symlink":
					if err = os.Symlink(path+".old", path); err != nil {
						if runtime.GOOS == "windows" {
							t.Skip(err)
						}
						t.Fatal(err)
					}
				}
			case "hardlink":
				err = os.Link(path, path+".published")
			case "other version":
				nonce = "b"
			case "unregistered":
				_, err = db.Exec("DELETE FROM assembly")
			case "empty ID":
				_, err = db.Exec("UPDATE assembly SET identity=''")
			case "outside":
				if err = reclaimAssembly(dir, "../"+filepath.Base(path), id); err != nil {
					t.Fatal(err)
				}
				if _, err = os.Stat(path); err != nil {
					t.Fatal(err)
				}
				return
			}
			if err != nil {
				t.Fatal(err)
			}
			fresh := scratch(t, db, dir, nonce)
			finishAssembly(db, fresh, nonce)
			if _, err = os.Lstat(fresh.Name()); !os.IsNotExist(err) {
				t.Fatal("current scratch survived")
			}
			if _, err = os.Lstat(path); kind == "owned" || kind == "missing" {
				if !os.IsNotExist(err) {
					t.Fatal("old scratch survived")
				}
			} else if err != nil {
				t.Fatal("unowned entry removed", err)
			}
			if b, e := os.ReadFile(other); e != nil || string(b) != "legacy" {
				t.Fatal("legacy file changed")
			}
			if kind == "replacement" {
				if b, e := os.ReadFile(path); e != nil || string(b) != "unrelated" {
					t.Fatal("replacement changed")
				}
			}
			var rows int
			if err = db.QueryRow("SELECT COUNT(*) FROM assembly WHERE nonce=?", nonce).Scan(&rows); err != nil || rows != 0 {
				t.Fatal("stale ledger entry", err)
			}
		})
	}
}
