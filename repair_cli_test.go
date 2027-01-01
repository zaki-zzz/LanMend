package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"testing"
)

func TestRepairCLI(t *testing.T) {
	const tail = 2*4096 + 43
	for _, tc := range []struct {
		name           string
		damage         int
		whole, payload int64
		atNew          bool
	}{
		{"first byte", 0, tail, 4096, false},
		{"short final page", block + tail - 1, block, 43, false},
		{"all intact", -1, block + tail, 0, false},
		{"whole at new beats damaged at old", 0, block + tail, 0, true},
	} {
		t.Run(tc.name, func(t *testing.T) {
			dir := seedRoot(t)
			old, dest := filepath.Join(dir, "old"), filepath.Join(dir, "new")
			data := seedFixture(block + tail)
			s := testSeedServer(t, dir, data)
			saved := bytes.Clone(data)
			if tc.damage >= 0 {
				saved[tc.damage] ^= 1
			}
			root := filepath.Join(dir, ".relay-interrupted")
			if err := os.Mkdir(root, 0700); err != nil {
				t.Fatal(err)
			}
			for i, b := range [][]byte{saved[:block], saved[block:]} {
				if err := saveBlock(filepath.Join(root, strconv.Itoa(i)), b); err != nil {
					t.Fatal(err)
				}
			}
			db, err := ledger()
			if err != nil {
				t.Fatal(err)
			}
			defer db.Close()
			if _, err := db.Exec("CREATE TABLE staging (path TEXT, hash TEXT, nonce TEXT, PRIMARY KEY(path,hash))"); err != nil {
				t.Fatal(err)
			}
			if _, err := db.Exec("INSERT INTO staging VALUES(?,?,?)", old, s.manifest.Sum, "interrupted"); err != nil {
				t.Fatal(err)
			}
			wantRows := 0
			if tc.atNew {
				cache := filepath.Join(dir, ".relay-existing")
				if err := os.Mkdir(cache, 0700); err != nil {
					t.Fatal(err)
				}
				if err := saveBlock(filepath.Join(cache, "0"), data[:block]); err != nil {
					t.Fatal(err)
				}
				if _, err := db.Exec("INSERT INTO staging VALUES(?,?,?)", dest, s.manifest.Sum, "existing"); err != nil {
					t.Fatal(err)
				}
				wantRows = 1
			}

			var out bytes.Buffer
			run := func(args ...string) error {
				out.Reset()
				return salvageCommand(context.Background(), args, strings.NewReader(s.code+"\n"), &out)
			}
			if err := run("plan-repair", old, dest); err != nil {
				t.Fatal(err)
			}
			var q struct {
				Receipt
				Checkpoint, Recovered, MapBytes int64
				Copies                          []int64
			}
			if err := json.Unmarshal(out.Bytes(), &q); err != nil {
				t.Fatal(err)
			}
			want := Receipt{Sum: s.manifest.Sum, Received: tc.payload, Reused: block + tail - tc.payload}
			if q.Receipt != want || q.Checkpoint != tc.whole || q.Recovered != want.Reused-tc.whole || len(q.Copies) != 0 ||
				q.MapBytes != s.maps.Load() || (q.MapBytes > 0) != (tc.payload > 0) || s.requests.Load() != 0 {
				t.Fatalf("preview %+v, want %+v, measured map bytes %d", q, want, s.maps.Load())
			}
			capBytes := strconv.FormatInt(tc.payload, 10)
			if tc.payload > 0 {
				if err := run("repair", old, dest, want.Sum, strconv.FormatInt(tc.payload-1, 10)); !errors.Is(err, errBudget) {
					t.Fatalf("one byte short: %v", err)
				}
			}
			if err := run("repair", old, dest, strings.Repeat("0", 64), capBytes); !errors.Is(err, errBudget) {
				t.Fatalf("wrong target: %v", err)
			}
			if err := run("plan-repair", old, old); !errors.Is(err, errSameDestination) {
				t.Fatalf("same target: %v", err)
			}
			if err := run("plan-repair", filepath.Join(dir, "unregistered"), dest); !errors.Is(err, errNoCheckpoint) {
				t.Fatalf("missing checkpoint: %v", err)
			}
			var rows int
			if err := db.QueryRow("SELECT (SELECT COUNT(*) FROM jobs) + (SELECT COUNT(*) FROM staging WHERE path=?)", dest).Scan(&rows); err != nil || rows != wantRows {
				t.Fatalf("unexpected ledger changes: %d, %v", rows, err)
			}
			if _, err := os.Lstat(dest); !os.IsNotExist(err) || s.requests.Load() != 0 {
				t.Fatalf("preview or refusal produced output or requested file bytes: %v", err)
			}
			before := s.maps.Load()
			if err := run("repair", old, dest, want.Sum, capBytes); err != nil {
				t.Fatal(err)
			}
			var result Receipt
			if err := json.Unmarshal(out.Bytes(), &result); err != nil || result != want ||
				s.payload.Load() != tc.payload || s.maps.Load()-before != q.MapBytes {
				t.Fatalf("receipt %+v, server payload %d, map bytes %d, error %v", result, s.payload.Load(), s.maps.Load()-before, err)
			}
			for path, b := range map[string][]byte{dest: data, filepath.Join(root, "0"): saved[:block], filepath.Join(root, "1"): saved[block:]} {
				if got, err := os.ReadFile(path); err != nil || !bytes.Equal(got, b) {
					t.Fatalf("wrong bytes at %s: %v", path, err)
				}
			}
			t.Logf("payload=%d, map bodies per scan=%d, recovered inside damaged blocks=%d", result.Received, q.MapBytes, q.Recovered)
		})
	}
}
