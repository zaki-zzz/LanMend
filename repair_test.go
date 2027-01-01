package main

import (
	"bytes"
	"context"
	"errors"
	"os"
	"path/filepath"
	"strconv"
	"testing"
)

func TestRepairWorkers(t *testing.T) {
	for _, name := range []string{"concurrent", "retained page changed", "whole chunk changed", "nothing reusable"} {
		t.Run(name, func(t *testing.T) {
			dir := seedRoot(t)
			count := 1
			if name == "concurrent" {
				count = workers + 1
			}
			data := seedFixture(count * block)
			s := testSeedServer(t, dir, data)
			old := filepath.Join(dir, "old")
			root := filepath.Join(dir, ".relay-registered")
			if err := os.Mkdir(root, 0700); err != nil {
				t.Fatal(err)
			}
			db, err := ledger()
			if err != nil {
				t.Fatal(err)
			}
			defer db.Close()
			if _, err := db.Exec("CREATE TABLE staging (path TEXT, hash TEXT, nonce TEXT, PRIMARY KEY(path,hash))"); err != nil {
				t.Fatal(err)
			}
			if _, err := db.Exec("INSERT INTO staging VALUES(?,?,?)", old, s.manifest.Sum, "registered"); err != nil {
				t.Fatal(err)
			}
			for i := 0; i < count; i++ {
				b := bytes.Clone(data[i*block : (i+1)*block])
				b[0] ^= 1
				if name == "nothing reusable" {
					clear(b)
				}
				if err := saveBlock(filepath.Join(root, strconv.Itoa(i)), b); err != nil {
					t.Fatal(err)
				}
			}
			// A change after review must not turn local bytes into a larger
			// remote request. Each mutation case has just one worker block.
			reviewed := false
			opts := receiveOptions{from: old, seeds: &seedSelection{repair: true}}
			opts.review = func(_ context.Context, q Receipt) error {
				reviewed = true
				if q.Received != int64(count*4096) {
					t.Fatalf("unexpected quote %+v", q)
				}
				if name == "concurrent" {
					return nil
				}
				pos := 4096
				if name == "whole chunk changed" {
					pos = block - 1
				}
				f, err := os.OpenFile(filepath.Join(root, "0"), os.O_WRONLY, 0)
				if err != nil {
					return err
				}
				defer f.Close()
				_, err = f.WriteAt([]byte{data[pos] ^ 1}, int64(pos))
				return err
			}
			dest := filepath.Join(dir, "out")
			r, err := seedRun(s, dest, opts)
			if name == "concurrent" {
				b, e := os.ReadFile(dest)
				if err != nil || e != nil || !reviewed || !bytes.Equal(b, data) ||
					s.payload.Load() != int64(count*4096) || r.Received != s.payload.Load() {
					t.Fatalf("parallel repair failed: %v %v %+v payload=%d", err, e, r, s.payload.Load())
				}
				return
			}
			want := errSeedChanged
			if name == "nothing reusable" {
				want = errNoReuse
			}
			if !errors.Is(err, want) || reviewed != (want != errNoReuse) || s.requests.Load() != 0 {
				t.Fatalf("got %v with %d data requests, review=%v", err, s.requests.Load(), reviewed)
			}
			if _, e := os.Lstat(dest); !os.IsNotExist(e) {
				t.Fatal("published after failed review")
			}
		})
	}
}
