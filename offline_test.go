package main

import (
	"bytes"
	"context"
	"database/sql"
	"errors"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

// Exercise the production SQLite and lock paths in a fresh user profile.
type offlineCase struct {
	path, dir, donor, nonce string
	db                      *sql.DB
	m                       Manifest
}

func newOfflineCase(t *testing.T, data []byte, badSum bool) offlineCase {
	t.Helper()
	base := t.TempDir()
	for _, key := range []string{"HOME", "APPDATA", "XDG_CONFIG_HOME"} {
		t.Setenv(key, base)
	}
	db, err := ledger()
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { db.Close() })
	m := Manifest{Size: int64(len(data)), Sum: digest(data)}
	for at := 0; at < len(data); at += block {
		m.Blocks = append(m.Blocks, digest(data[at:min(at+block, len(data))]))
	}
	if badSum {
		m.Sum = digest([]byte("different source"))
	}
	x := offlineCase{path: filepath.Join(base, "目标.bin"), dir: filepath.Join(base, ".relay-trial"), nonce: "trial", donor: filepath.Join(base, "source copy"), db: db, m: m}
	if err = os.Mkdir(x.dir, 0700); err != nil {
		t.Fatal(err)
	}
	if _, err = db.Exec("CREATE TABLE staging (path TEXT, hash TEXT, nonce TEXT, PRIMARY KEY(path,hash))"); err != nil {
		t.Fatal(err)
	}
	if _, err = db.Exec("INSERT INTO staging VALUES(?,?,?)", x.path, m.Sum, x.nonce); err != nil {
		t.Fatal(err)
	}
	if _, err = db.Exec("INSERT INTO jobs VALUES(?,'paused',0,?)", x.path, m.Size); err != nil {
		t.Fatal(err)
	}
	if err = rememberOffline(t.Context(), db, x.path, x.nonce, m); err != nil {
		t.Fatal(err)
	}
	return x
}

func offlineWrite(t *testing.T, path string, b []byte) {
	t.Helper()
	if err := os.WriteFile(path, b, 0600); err != nil {
		t.Fatal(err)
	}
}

func offlineAssertBytes(t *testing.T, path string, want []byte) {
	t.Helper()
	got, err := os.ReadFile(path)
	if err != nil || !bytes.Equal(got, want) {
		t.Fatalf("wrong contents in %s: size %d, err %v", filepath.Base(path), len(got), err)
	}
}

func (x offlineCase) noOutput(t *testing.T) {
	t.Helper()
	if _, err := os.Lstat(x.path); !os.IsNotExist(err) {
		t.Fatalf("unexpected output: %v", err)
	}
	entries, err := os.ReadDir(x.dir)
	if err != nil {
		t.Fatal(err)
	}
	for _, e := range entries {
		if strings.HasPrefix(e.Name(), "assemble-") {
			t.Fatalf("left temporary file %q", e.Name())
		}
	}
	var state string
	if err = x.db.QueryRow("SELECT state FROM jobs WHERE path=?", x.path).Scan(&state); err != nil || state != "paused" {
		t.Fatal(state, err)
	}
}

func TestOfflineShiftedDonor(t *testing.T) {
	// The donor has usable data on both sides of a mid-block edit. The
	// touched block must come from the checkpoint. Test both shift signs.
	full := bytes.Join([][]byte{bytes.Repeat([]byte{1}, block), bytes.Repeat([]byte{2}, block), bytes.Repeat([]byte{3}, block), []byte("short final block")}, nil)
	at := block + 213
	for _, tc := range []struct {
		name  string
		donor []byte
	}{
		{"new header", bytes.Join([][]byte{[]byte("header!"), full}, nil)},
		{"insert", bytes.Join([][]byte{full[:at], []byte("inserted!"), full[at:]}, nil)},
		{"delete", bytes.Join([][]byte{full[:at], full[at+37:]}, nil)},
		{"append", bytes.Join([][]byte{full, []byte("extra trailer")}, nil)},
	} {
		t.Run(tc.name, func(t *testing.T) {
			x := newOfflineCase(t, full, false)
			offlineWrite(t, filepath.Join(x.dir, "1"), full[block:2*block])
			offlineWrite(t, x.donor, tc.donor)
			want := offlineReport{Size: x.m.Size, Sum: x.m.Sum, Cached: block, Donor: x.m.Size - block}
			for _, save := range []bool{false, true} {
				q, err := finishOffline(t.Context(), x.path, x.donor, save, x.m.Sum)
				if err != nil || q != want {
					t.Fatal(save, q, err)
				}
				if !save {
					x.noOutput(t)
				}
			}
			offlineAssertBytes(t, x.path, full)
			offlineAssertBytes(t, x.donor, tc.donor)
			var state string
			var done, total int64
			if err := x.db.QueryRow("SELECT state,done,total FROM jobs WHERE path=?", x.path).Scan(&state, &done, &total); err != nil || state != "verified" || done != x.m.Size || total != x.m.Size {
				t.Fatal(state, done, total, err)
			}
			if _, _, err := offlineRecord(t.Context(), x.db, x.path); !errors.Is(err, errNoOffline) {
				t.Fatal("stale record", err)
			}
		})
	}
}

func TestOfflineRepetition(t *testing.T) {
	part := bytes.Repeat([]byte{0x7b}, block)
	full := bytes.Repeat(part, 2)
	for _, mode := range []string{"cache", "donor"} {
		t.Run(mode, func(t *testing.T) {
			x := newOfflineCase(t, full, false)
			var donor string
			want := offlineReport{Size: x.m.Size, Sum: x.m.Sum}
			// Block zero is damaged. A single known copy supplies both positions.
			offlineWrite(t, filepath.Join(x.dir, "0"), make([]byte, block))
			if mode == "cache" {
				offlineWrite(t, filepath.Join(x.dir, "1"), part)
				want.Cached = x.m.Size
			} else {
				donor = x.donor
				offlineWrite(t, donor, part)
				want.Donor = x.m.Size
			}
			if q, err := finishOffline(t.Context(), x.path, donor, true, ""); err != nil || q != want {
				t.Fatal(q, err)
			}
			offlineAssertBytes(t, x.path, full)
		})
	}
}

func TestOfflineNoPublication(t *testing.T) {
	b := []byte("verified small file")
	t.Run("wrong whole file checksum", func(t *testing.T) {
		x := newOfflineCase(t, b, true)
		part := filepath.Join(x.dir, "0")
		offlineWrite(t, part, b)
		if _, err := finishOffline(t.Context(), x.path, "", true, x.m.Sum); !errors.Is(err, errOfflineMismatch) {
			t.Fatal(err)
		}
		x.noOutput(t)
		offlineAssertBytes(t, part, b)
	})
	t.Run("expired manifest", func(t *testing.T) {
		x := newOfflineCase(t, b, false)
		offlineWrite(t, filepath.Join(x.dir, "0"), b)
		if _, err := finishOffline(t.Context(), x.path, "", true, digest([]byte("other file"))); !errors.Is(err, errOfflineChanged) {
			t.Fatal(err)
		}
		if _, err := x.db.Exec("UPDATE staging SET nonce='replaced'"); err != nil {
			t.Fatal(err)
		}
		if _, err := finishOffline(t.Context(), x.path, "", true, ""); !errors.Is(err, errNoOffline) {
			t.Fatal(err)
		}
		x.noOutput(t)
	})
	t.Run("cancelled", func(t *testing.T) {
		x := newOfflineCase(t, b, false)
		offlineWrite(t, filepath.Join(x.dir, "0"), b)
		ctx, cancel := context.WithCancel(t.Context())
		cancel()
		if _, err := finishOffline(ctx, x.path, "", true, ""); !errors.Is(err, context.Canceled) {
			t.Fatal(err)
		}
		x.noOutput(t)
	})
	t.Run("locked and occupied", func(t *testing.T) {
		x := newOfflineCase(t, b, false)
		offlineWrite(t, filepath.Join(x.dir, "0"), b)
		lock, err := lockJob(x.path)
		if err != nil {
			t.Fatal(err)
		}
		_, err = finishOffline(t.Context(), x.path, "", true, "")
		lock.Close()
		if err == nil {
			t.Fatal("destination lock ignored")
		}
		x.noOutput(t)
		original := []byte("untouched")
		offlineWrite(t, x.path, original)
		if _, err = finishOffline(t.Context(), x.path, "", true, ""); err == nil {
			t.Fatal("destination overwritten")
		}
		offlineAssertBytes(t, x.path, original)
	})
	t.Run("shared cache", func(t *testing.T) {
		x := newOfflineCase(t, b, false)
		offlineWrite(t, x.donor, b)
		if err := os.Link(x.donor, filepath.Join(x.dir, "0")); err != nil {
			t.Skip(err)
		}
		q, err := finishOffline(t.Context(), x.path, "", true, "")
		if !errors.Is(err, errOfflineIncomplete) || q.Missing != x.m.Size {
			t.Fatal(q, err)
		}
		x.noOutput(t)
		offlineAssertBytes(t, x.donor, b)
	})
	t.Run("donor link", func(t *testing.T) {
		x := newOfflineCase(t, b, false)
		file := filepath.Join(x.dir, "0")
		offlineWrite(t, file, b)
		if err := os.Symlink(file, x.donor); err != nil {
			t.Skip(err)
		}
		if _, err := finishOffline(t.Context(), x.path, x.donor, true, ""); err == nil {
			t.Fatal("followed a donor symlink")
		}
		x.noOutput(t)
	})
	t.Run("donor inside cache", func(t *testing.T) {
		x := newOfflineCase(t, b, false)
		file := filepath.Join(x.dir, "0")
		offlineWrite(t, file, b)
		if _, err := finishOffline(t.Context(), x.path, file, true, ""); !errors.Is(err, errOfflineDonor) {
			t.Fatal("temporary block accepted as a donor", err)
		}
		x.noOutput(t)
		offlineAssertBytes(t, file, b)
	})
}

func TestOfflineChangedWhileAssembling(t *testing.T) {
	for _, mode := range []string{"donor", "cache"} {
		t.Run(mode, func(t *testing.T) {
			b := []byte("initial bytes")
			x := newOfflineCase(t, b, false)
			root, err := os.OpenRoot(x.dir)
			if err != nil {
				t.Fatal(err)
			}
			defer root.Close()
			var f *os.File
			file := filepath.Join(x.dir, "0")
			if mode == "donor" {
				file = x.donor
			}
			offlineWrite(t, file, b)
			if mode == "donor" {
				f, err = regular(x.donor)
				if err != nil {
					t.Fatal(err)
				}
				defer f.Close()
			}
			q, found, err := offlineSources(t.Context(), root, f, x.m)
			if err != nil || q.Missing != 0 {
				t.Fatal(q, err)
			}
			// The file changes between scanning and copying. Preserve the length.
			offlineWrite(t, file, bytes.Repeat([]byte{0}, len(b)))
			err = publishOffline(t.Context(), x.db, x.path, x.nonce, x.m, root, f, found)
			if !errors.Is(err, errOfflineChanged) {
				t.Fatal(err)
			}
			x.noOutput(t)
		})
	}
}
