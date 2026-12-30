package main

import (
	"bytes"
	"context"
	"crypto/sha256"
	"crypto/sha3"
	"errors"
	"os"
	"path/filepath"
	"slices"
	"testing"
)

// One missing FastCDC chunk, one verified right neighbour. Pages 0..7
// lie before the first possible FastCDC cut. Check the sender's actual
// writes independently of both the quote and the receiver's receipt.
func TestJoinVerifiedPagesTLS(t *testing.T) {
	const page = 4096
	source := sha3.SumSHAKE256([]byte("LanMend join v1"), block)
	keys := chunkKeys(source)
	if len(keys) < 2 || keys[0].length < 8*page {
		t.Fatal("expected room for eight pages followed by an anchor")
	}
	mapBytes := int64(len(keys)*wirePiece + ((keys[0].length+page-1)/page)*sha256.Size)

	for _, tc := range []struct {
		name        string
		secondStart int
		remotePages int
	}{
		{"complement", 4, 0},
		{"reversed", 4, 0},
		{"alternating", 4, 0},
		{"both shifted", 4, 0},
		{"shared hole", 3, 1},
		{"identical damage", 0, 4},
		{"no second anchor", 4, 0},
		{"no common page", 4, 4},
		{"second donor changed", 3, 1},
	} {
		t.Run(tc.name, func(t *testing.T) {
			dir := seedRoot(t)
			srv := testSeedServer(t, dir, source)
			dest := filepath.Join(dir, "output")
			paths := []string{filepath.Join(dir, "a"), filepath.Join(dir, "b")}
			copies := [][]byte{bytes.Clone(source), bytes.Clone(source)}
			for i, first := range []int{0, tc.secondStart} {
				for n := 0; n < 4; n++ {
					j := first + n
					if tc.name == "alternating" {
						j = 2*n + i
					}
					copies[i][j*page+17] ^= 1
				}
				if tc.name == "both shifted" {
					copies[i] = append([]byte("shifted"), copies[i]...)
				}
			}
			if tc.name == "no second anchor" {
				// The two copies still share verified content in the damaged chunk.
				clear(copies[1][keys[0].length:])
			}
			if tc.name == "no common page" {
				// B has exactly the four missing pages but no shared reference.
				copies[1] = copies[1][:4*page]
			}
			if tc.name == "reversed" {
				slices.Reverse(copies)
			}
			for i, path := range paths {
				if err := os.WriteFile(path, copies[i], 0600); err != nil {
					t.Fatal(err)
				}
			}
			seed := &seedSelection{paths: paths, fine: true}
			opts := receiveOptions{seeds: seed, review: func(context.Context, Receipt) error { return errPlanOnly }}
			if _, err := seedRun(srv, dest, opts); !errors.Is(err, errPlanOnly) {
				t.Fatal(err)
			}

			payload := int64(tc.remotePages * page)
			first := int64(len(source) - 4*page)
			want := Receipt{Sum: digest(source), Received: payload, Reused: int64(len(source)) - payload}
			credit := []int64{first, want.Reused - first}
			q := seed.quote
			if q.Receipt != want || q.Checkpoint != 0 || !slices.Equal(q.Copies, credit) {
				t.Fatalf("got %+v, want %+v, copies %v", q, want, credit)
			}
			if q.MapBytes != mapBytes || srv.maps.Load() != mapBytes || srv.requests.Load() != 0 {
				t.Fatalf("unexpected preview traffic: map quote %d, actual %d, requests %d", q.MapBytes, srv.maps.Load(), srv.requests.Load())
			}
			opts.review = func(_ context.Context, r Receipt) error {
				if r != want || !slices.Equal(seed.quote.Copies, credit) || srv.maps.Load() != 2*mapBytes || srv.requests.Load() != 0 {
					t.Fatalf("unexpected replan: %+v, maps %d, requests %d", seed.quote, srv.maps.Load(), srv.requests.Load())
				}
				if tc.name == "second donor changed" {
					// Page zero is unique to B. There is also a real gap
					// on page three, so a premature fetch is observable.
					copies[1][0] ^= 1
					return os.WriteFile(paths[1], copies[1], 0600)
				}
				return nil
			}
			got, err := seedRun(srv, dest, opts)
			if tc.name == "second donor changed" {
				if !errors.Is(err, errSeedChanged) || srv.requests.Load() != 0 || srv.payload.Load() != 0 {
					t.Fatalf("stale page: err %v, requests %d, payload %d", err, srv.requests.Load(), srv.payload.Load())
				}
				if _, err := os.Stat(dest); !os.IsNotExist(err) {
					t.Fatalf("unexpected output: %v", err)
				}
				return
			}
			if err != nil || got != want || srv.payload.Load() != payload || srv.maps.Load() != 2*mapBytes || (payload == 0 && srv.requests.Load() != 0) {
				t.Fatalf("receive: %+v, err %v, payload %d, maps %d, requests %d", got, err, srv.payload.Load(), srv.maps.Load(), srv.requests.Load())
			}
			if saved, err := os.ReadFile(dest); err != nil || !bytes.Equal(saved, source) {
				t.Fatalf("incorrect result: %v", err)
			}
			for i, path := range paths {
				if b, err := os.ReadFile(path); err != nil || !bytes.Equal(b, copies[i]) {
					t.Fatalf("copy %d changed: %v", i, err)
				}
			}
		})
	}
}
