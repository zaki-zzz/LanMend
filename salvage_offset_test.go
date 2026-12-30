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

func TestOffsetIndependentTLS(t *testing.T) {
	source := sha3.SumSHAKE256([]byte("LanMend offset holdout 1"), block)
	header := sha3.SumSHAKE256([]byte("LanMend header v1"), 65536)
	keys := chunkKeys(source)
	maps := int64(len(keys)*wirePiece + ((keys[0].length+salvagePageSize-1)/salvagePageSize)*sha256.Size)
	for _, order := range []string{"ab", "ba"} {
		t.Run(order, func(t *testing.T) {
			dir := seedRoot(t)
			srv := testSeedServer(t, dir, source)
			dest := filepath.Join(dir, "out")
			paths := []string{filepath.Join(dir, "a"), filepath.Join(dir, "b")}
			for i, path := range paths {
				donor := bytes.Clone(source)
				for j := 0; j < 4; j++ {
					donor[(4*i+j)*salvagePageSize+17] ^= 1
				}
				if i == 1 {
					donor = append(header, donor...)
					// B resynchronizes only at the fourth target chunk.
					cuts := chunkKeys(donor[:block])
					if slices.Contains(cuts, keys[1]) || slices.Contains(cuts, keys[2]) || !slices.Contains(cuts, keys[3]) {
						t.Fatal("fixture no longer requires a farther neighbour")
					}
				}
				if err := os.WriteFile(path, donor, 0600); err != nil {
					t.Fatal(err)
				}
			}
			if order == "ba" {
				slices.Reverse(paths)
			}
			got, err := seedRun(srv, dest, receiveOptions{
				seeds:  &seedSelection{paths: paths, fine: true},
				review: func(context.Context, Receipt) error { return nil },
			})
			if err != nil || got.Received != 0 || got.Reused != block || srv.payload.Load() != 0 || srv.maps.Load() != maps {
				t.Fatalf("got %+v, err %v, payload %d maps %d", got, err, srv.payload.Load(), srv.maps.Load())
			}
			if saved, err := os.ReadFile(dest); err != nil || !bytes.Equal(saved, source) {
				t.Fatal("incorrect result", err)
			}
		})
	}
}

func TestOffsetOneAnchorPerFilePerSide(t *testing.T) {
	part := func(n, file int, at int64) seedPart {
		return seedPart{seedKey{length: n}, seedRef{file, at}}
	}
	parts := []seedPart{
		part(13, 2, 999), part(12, 2, 200), part(11, 1, 100), part(10, 0, 0),
		part(40, 0, 0), // target
		part(15, 2, 80), part(16, 2, 700), part(17, 3, 999),
	}
	p := seedPlan{files: make([]*os.File, 3), shifts: map[seedKey][]seedRef{
		parts[3].seedKey: {{2, 999}}, // skip unmatched parts
		parts[2].seedKey: {{3, 210}},
		parts[1].seedKey: {{3, 999}}, // already seen nearer on the left
		parts[5].seedKey: {{1, 90}},
		parts[6].seedKey: {{3, 300}},
	}}
	got := p.pageAnchors(parts, 4)
	shared := []pageAnchor{{parts[2], 121}, {parts[5], 40}}
	// Both immediate alternatives come before either farther one.
	extra := []pageAnchor{
		{part(11, 3, 210), 231}, {part(15, 1, 90), 50},
		{parts[1], 233}, {part(16, 3, 300), 245},
	}
	if !slices.Equal(got.shared, shared) || !slices.Equal(got.extra, extra) {
		t.Fatalf("wrong candidate offsets or order: %+v", got)
	}
}

func TestOffsetNoIntactAnchorTLS(t *testing.T) {
	source := sha3.SumSHAKE256([]byte("LanMend offset holdout 1"), block)
	keys := chunkKeys(source)
	dir := seedRoot(t)
	srv := testSeedServer(t, dir, source)
	dest := filepath.Join(dir, "out")
	a, b := bytes.Clone(source), bytes.Clone(source)
	for j := 0; j < 4; j++ {
		a[j*salvagePageSize+17] ^= 1
		b[(4+j)*salvagePageSize+17] ^= 1
	}
	// B still has every page A needs, but cannot supply a complete
	// neighbouring chunk to establish the position of those pages.
	at := keys[0].length
	for _, key := range keys[1:] {
		b[at] ^= 1
		at += key.length
	}
	b = append(sha3.SumSHAKE256([]byte("LanMend header v1"), 65536), b...)
	paths := []string{filepath.Join(dir, "a"), filepath.Join(dir, "b")}
	for i, data := range [][]byte{a, b} {
		if err := os.WriteFile(paths[i], data, 0600); err != nil {
			t.Fatal(err)
		}
	}
	got, err := seedRun(srv, dest, receiveOptions{
		seeds:  &seedSelection{paths: paths, fine: true},
		review: func(context.Context, Receipt) error { return nil },
	})
	want := int64(4 * salvagePageSize)
	if err != nil || got.Received != want || srv.payload.Load() != want {
		t.Fatalf("expected %d bytes without a matching anchor, got %+v, err %v", want, got, err)
	}
	if saved, err := os.ReadFile(dest); err != nil || !bytes.Equal(saved, source) {
		t.Fatalf("incorrect result: %v", err)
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
		refs := p.pageAnchors([]seedPart{{seedKey: keys[0]}, near}, 0)
		v, err := p.joinPages(context.Background(), refs, keys[0],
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
