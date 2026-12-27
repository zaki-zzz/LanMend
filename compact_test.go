package main

import (
	"bytes"
	"context"
	"database/sql"
	"errors"
	"os"
	"path/filepath"
	"slices"
	"sync"
	"testing"
)

func compactLedger(t *testing.T) (*sql.DB, string) {
	t.Helper()
	db, err := ledgerAt(t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { db.Close() })
	if _, err = db.Exec("CREATE TABLE staging(path TEXT,hash TEXT,nonce TEXT, PRIMARY KEY(path,hash))"); err != nil {
		t.Fatal(err)
	}
	return db, filepath.Join(t.TempDir(), "result")
}

func compactAttempt(t *testing.T, db *sql.DB, path string, m Manifest, get readPeer) (Receipt, error) {
	t.Helper()
	ctx, cancel := context.WithCancel(t.Context())
	defer cancel()
	return receiveCompact(ctx, cancel, db, path, m, get, func(int64, int64) {})
}

func TestCompactVerifiedOffsets(t *testing.T) {
	db, path := compactLedger(t)
	a := bytes.Repeat([]byte{7}, block)
	b := make([]byte, block)
	c := []byte("short last block")
	whole := bytes.Join([][]byte{a, b, c}, nil)
	m := Manifest{Size: int64(len(whole)), Sum: digest(whole), Blocks: []string{digest(a), digest(b), digest(c)}}
	f, err := openCompact(t.Context(), db, path, m)
	if err != nil {
		t.Fatal(err)
	}
	defer f.Close()
	// Block 0 is damaged, 1 is an uncommitted all-zero hole, 2 is valid.
	if _, err = f.WriteAt(c, 2*block); err != nil {
		t.Fatal(err)
	}
	if err = f.Sync(); err != nil {
		t.Fatal(err)
	}
	if _, err = db.Exec("INSERT INTO compact_blocks VALUES(?,0),(?,2)", f.nonce, f.nonce); err != nil {
		t.Fatal(err)
	}
	if err = f.Close(); err != nil {
		t.Fatal(err)
	}
	var got []string
	var mu sync.Mutex
	r, err := compactAttempt(t, db, path, m, func(route string, n int64) ([]byte, error) {
		mu.Lock()
		defer mu.Unlock()
		got = append(got, route)
		switch route {
		case "/block/0":
			return a, nil
		case "/block/1":
			return b, nil
		}
		return nil, errors.New("unexpected request")
	})
	slices.Sort(got)
	if err != nil || !slices.Equal(got, []string{"/block/0", "/block/1"}) || r.Reused != int64(len(c)) || r.Received != 2*block {
		t.Fatal(err, got, r)
	}
	if data, err := os.ReadFile(path); err != nil || !bytes.Equal(whole, data) {
		t.Fatal("bad output", err)
	}
	if st, err := os.Stat(path); err != nil || !os.SameFile(f.original, st) {
		t.Fatal("used a second file", err)
	}
	var n int
	if err = db.QueryRow("SELECT (SELECT COUNT(*) FROM compact)+(SELECT COUNT(*) FROM compact_blocks)").Scan(&n); err != nil || n != 0 {
		t.Fatal(err, n)
	}
}

func TestCompactIdentity(t *testing.T) {
	for _, kind := range []string{"other source", "changed length", "missing", "replaced", "hard link", "symlink", "invalid nonce", "invalid index"} {
		t.Run(kind, func(t *testing.T) {
			db, path := compactLedger(t)
			b := []byte("expected")
			m := Manifest{Size: int64(len(b)), Sum: digest(b), Blocks: []string{digest(b)}}
			f, err := openCompact(t.Context(), db, path, m)
			if err != nil {
				t.Fatal(err)
			}
			if err = f.Close(); err != nil {
				t.Fatal(err)
			}
			name := f.Name()
			switch kind {
			case "other source":
				m.Sum = digest([]byte("another!"))
			case "changed length":
				err = os.Truncate(name, 0)
			case "missing":
				err = os.Remove(name)
			case "replaced", "symlink":
				if err = os.Rename(name, path+".old"); err != nil {
					t.Fatal(err)
				}
				if kind == "replaced" {
					err = os.WriteFile(name, b, 0600)
				} else if err = os.Symlink(path+".old", name); err != nil {
					t.Skip(err)
				}
			case "hard link":
				err = os.Link(name, path+".outside")
			case "invalid nonce":
				_, err = db.Exec("UPDATE compact SET nonce=?", "../elsewhere")
			case "invalid index":
				_, err = db.Exec("INSERT INTO compact_blocks VALUES(?,1)", f.nonce)
			}
			if err != nil {
				t.Fatal(err)
			}
			retry, err := openCompact(t.Context(), db, path, m)
			if err == nil {
				retry.Close()
				t.Fatal("unexpected resume")
			}
			if kind == "other source" && !errors.Is(err, errCompactVersion) {
				t.Fatal(err)
			}
			if _, err = os.Lstat(path); !os.IsNotExist(err) {
				t.Fatal("published on failure")
			}
		})
	}
}

func TestCompactPublishing(t *testing.T) {
	for _, kind := range []string{"empty", "bad block", "bad file", "destination appeared", "ordinary checkpoint", "disk changed", "paused"} {
		t.Run(kind, func(t *testing.T) {
			db, path := compactLedger(t)
			b := []byte("ab")
			m := Manifest{Size: 2, Sum: digest(b), Blocks: []string{digest(b)}}
			if kind == "empty" {
				m = Manifest{Sum: digest(nil)}
			}
			if kind == "bad file" {
				m.Sum = digest([]byte("ba"))
			}
			if kind == "ordinary checkpoint" {
				if _, err := db.Exec("INSERT INTO staging VALUES(?,?,?)", path, m.Sum, "older"); err != nil {
					t.Fatal(err)
				}
				if err := os.Mkdir(filepath.Join(filepath.Dir(path), ".relay-older"), 0700); err != nil {
					t.Fatal(err)
				}
			}
			ctx, cancel := context.WithCancel(t.Context())
			defer cancel()
			r, err := receiveCompact(ctx, cancel, db, path, m, func(route string, n int64) ([]byte, error) {
				if kind == "bad block" {
					return []byte("xx"), nil
				}
				if kind == "destination appeared" {
					return b, os.WriteFile(path, []byte("other"), 0600)
				}
				return b, nil
			}, func(int64, int64) {
				if kind == "paused" {
					cancel()
				}
				if kind == "disk changed" {
					names, e := filepath.Glob(filepath.Join(filepath.Dir(path), ".lanmend-*"))
					if e != nil || len(names) != 1 {
						t.Error("missing file")
						return
					}
					g, e := os.OpenFile(names[0], os.O_WRONLY, 0)
					if e != nil {
						t.Error(e)
						return
					}
					defer g.Close()
					if _, e = g.WriteAt([]byte{0}, 1); e != nil {
						t.Error(e)
					}
				}
			})
			result, readErr := os.ReadFile(path)
			if kind == "empty" {
				if err != nil || readErr != nil || len(result) != 0 || r.Sum != m.Sum {
					t.Fatal(err, readErr, r)
				}
				return
			}
			if err == nil {
				t.Fatal("expected refusal")
			}
			if kind == "ordinary checkpoint" && !errors.Is(err, errUseRegular) {
				t.Fatal(err)
			}
			if kind == "destination appeared" {
				if readErr != nil || string(result) != "other" {
					t.Fatal("clobbered destination", readErr)
				}
			} else if !os.IsNotExist(readErr) {
				t.Fatal("unexpected output")
			}
			if kind == "paused" || kind == "disk changed" {
				retry, err := compactAttempt(t, db, path, m, func(string, int64) ([]byte, error) { return b, nil })
				if err != nil || (retry.Reused == 2) != (kind == "paused") {
					t.Fatal(retry, err)
				}
			}
		})
	}
}
