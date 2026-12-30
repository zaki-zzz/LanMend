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

func TestOffsetDonorsTLS(t *testing.T) {
	source := sha3.SumSHAKE256([]byte("LanMend join v1"), block)
	keys := chunkKeys(source)
	const page = salvagePageSize
	maps := int64(len(keys)*wirePiece + ((keys[0].length+page-1)/page)*sha256.Size)
	for _, tc := range []struct {
		name          string
		secondStart   int
		reverse, edit bool
	}{
		{"complement", 4, false, false},
		{"reverse", 4, true, false},
		{"shared", 3, false, false},
		{"shared reverse", 3, true, false},
		{"identical", 0, false, false},
		{"changed after review", 3, false, true},
	} {
		t.Run(tc.name, func(t *testing.T) {
			dir := seedRoot(t)
			srv := testSeedServer(t, dir, source)
			dest := filepath.Join(dir, "out")
			paths := []string{filepath.Join(dir, "a"), filepath.Join(dir, "b")}
			for i, start := range []int{0, tc.secondStart} {
				donor := bytes.Clone(source)
				for j := start; j < start+4; j++ {
					donor[j*page+17] ^= 1
				}
				if i == 1 {
					donor = append(bytes.Repeat([]byte("X"), 37), donor...)
				}
				if err := os.WriteFile(paths[i], donor, 0600); err != nil {
					t.Fatal(err)
				}
			}
			first := int64(len(source) - 4*page)
			if tc.reverse {
				slices.Reverse(paths)
				// The prefix splits the final chunk at the block boundary.
				// The unprefixed donor supplies that complete chunk.
				first -= int64(keys[len(keys)-1].length)
			}
			payload := int64((4 - tc.secondStart) * page)
			want := Receipt{Sum: digest(source), Received: payload, Reused: int64(len(source)) - payload}
			seeds := &seedSelection{paths: paths, fine: true}
			got, err := seedRun(srv, dest, receiveOptions{seeds: seeds, review: func(_ context.Context, r Receipt) error {
				q := seeds.quote
				if r != want || !slices.Equal(q.Copies, []int64{first, want.Reused - first}) || q.MapBytes != maps {
					t.Fatalf("unexpected plan: %+v", q)
				}
				if tc.edit {
					// Page zero was credited to B. One other page needs the sender.
					return os.Truncate(paths[1], 37)
				}
				return nil
			}})
			if tc.edit {
				if !errors.Is(err, errSeedChanged) || srv.requests.Load() != 0 {
					t.Fatalf("stale shifted page: %v, requests %d", err, srv.requests.Load())
				}
				return
			}
			if err != nil || got != want || srv.payload.Load() != payload || srv.maps.Load() != maps {
				t.Fatalf("got %+v, err %v, payload %d maps %d", got, err, srv.payload.Load(), srv.maps.Load())
			}
			if saved, err := os.ReadFile(dest); err != nil || !bytes.Equal(saved, source) {
				t.Fatalf("incorrect result: %v", err)
			}
		})
	}
}

func TestOffsetFirstMatchAndStaleNeighbour(t *testing.T) {
	source := sha3.SumSHAKE256([]byte("LanMend join v1"), block)
	keys := chunkKeys(source)
	at := int64(keys[0].length)
	shifted := append(bytes.Repeat([]byte("X"), 37), source...)
	dir := t.TempDir()
	paths := []string{filepath.Join(dir, "a"), filepath.Join(dir, "b"), filepath.Join(dir, "c")}
	// B first matches at A's own position. C first matches at offset +37.
	// Neither file may contribute a second position from the next block.
	for i, prefix := range [][]byte{source, source, shifted[:block]} {
		data := bytes.Clone(prefix)
		if i != 2 {
			data[17] ^= 1
		}
		if i != 0 {
			data = append(data, shifted...)
		}
		if err := os.WriteFile(paths[i], data, 0600); err != nil {
			t.Fatal(err)
		}
	}
	p := seedPlan{shifts: make(map[seedKey][]seedRef)}
	defer p.close()
	index, err := p.index(context.Background(), paths)
	if err != nil {
		t.Fatal(err)
	}
	if !slices.Equal(p.shifts[keys[1]], []seedRef{{3, at + 37}}) {
		t.Fatalf("wrong occurrences: %v", p.shifts[keys[1]])
	}
	near := seedPart{keys[1], index[keys[1]].ref()}
	check := func(missing int) {
		t.Helper()
		v, err := p.joinPages(context.Background(), []pageAnchor{{near, 0}}, keys[0],
			salvagePageMap(source[:at]), make([]byte, block))
		if err != nil || v.remote(0) != (missing != 0) || v.missing != missing {
			t.Fatalf("missing %d, want %d: %v", v.missing, missing, err)
		}
	}
	check(0)
	// C still has the page at +37 but its indexed neighbour no longer matches.
	shifted[at+37] ^= 1
	if err := os.WriteFile(paths[2], shifted, 0600); err != nil {
		t.Fatal(err)
	}
	check(salvagePageSize)
}
