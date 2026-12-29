package main

import (
	"bytes"
	"context"
	"crypto/sha256"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestFineTLSBudgetMapsAndMutation(t *testing.T) {
	for _, mode := range []string{"fixed", "moved", "mutate", "refuse", "three holes", "empty"} {
		t.Run(mode, func(t *testing.T) {
			dir := seedRoot(t)
			donor, dest := filepath.Join(dir, "copy"), filepath.Join(dir, "saved")
			data := seedFixture(block)
			src := testSeedServer(t, dir, data)
			keys := chunkKeys(data)
			if len(keys) < 6 {
				t.Fatal("fixture too short")
			}
			damage := bytes.Clone(data)
			damage[1] ^= 1
			expected := salvagePageSize
			maps := len(keys)*wirePiece + len(salvagePageMap(data[:keys[0].length]))
			switch mode {
			case "moved":
				damage = append([]byte("moved sample"), damage...)
			case "three holes":
				pos := 0
				for j := 0; j <= 4; j++ {
					if j == 2 || j == 4 {
						damage[pos+1] ^= 1
					}
					pos += keys[j].length
				}
				expected += salvagePageSize + keys[4].length
				maps += len(salvagePageMap(data[:keys[2].length]))
			case "empty":
				clear(damage)
				expected = len(data)
				maps = len(keys) * wirePiece
			}
			if err := os.WriteFile(donor, damage, 0600); err != nil {
				t.Fatal(err)
			}
			seed := &seedSelection{paths: []string{donor}, fine: true}
			opts := receiveOptions{seeds: seed, review: func(context.Context, Receipt) error { return errPlanOnly }}
			if _, err := seedRun(src, dest, opts); !errors.Is(err, errPlanOnly) {
				t.Fatal(err)
			}
			quote := seed.quote
			if quote.Received != int64(expected) || quote.MapBytes != int64(maps) || quote.MapBytes != src.maps.Load() || quote.Copies[0] != int64(len(data)-expected) || src.requests.Load() != 0 {
				t.Fatalf("quote %+v want %d + %d", quote, expected, maps)
			}
			opts.review = func(_ context.Context, r Receipt) error {
				if src.requests.Load() != 0 || quote.Receipt != r || src.maps.Load() != 2*quote.MapBytes {
					t.Fatal("replanned payload or map changed")
				}
				if mode == "mutate" {
					damage[salvagePageSize+1] ^= 2
					return os.WriteFile(donor, damage, 0600)
				}
				if mode == "refuse" {
					return errBudget
				}
				return nil
			}
			result, err := seedRun(src, dest, opts)
			if mode == "mutate" || mode == "refuse" {
				want := errSeedChanged
				if mode == "refuse" {
					want = errBudget
				}
				if !errors.Is(err, want) || src.requests.Load() != 0 {
					t.Fatal("unexpected request", err)
				}
				if _, e := os.Stat(dest); !os.IsNotExist(e) {
					t.Fatal("destination created")
				}
				return
			}
			if err != nil || result != quote.Receipt || src.payload.Load() != result.Received || src.maps.Load() != 2*quote.MapBytes {
				t.Fatal(result, err, src.payload.Load())
			}
			written, err := os.ReadFile(dest)
			if err != nil || !bytes.Equal(written, data) {
				t.Fatal("output mismatch", err)
			}
			t.Logf("payload=%d, maps per scan=%d, requests=%d", result.Received, quote.MapBytes, src.requests.Load())
		})
	}
}

func TestFineReadFailureAndShortLastPage(t *testing.T) {
	dir := t.TempDir()
	b := seedFixture(2*salvagePageSize + 43)
	f, err := os.CreateTemp(dir, "copy")
	if err != nil {
		t.Fatal(err)
	}
	defer f.Close()
	if _, err = f.Write(b[:2*salvagePageSize]); err != nil {
		t.Fatal(err)
	}
	init := func() *seedPlan {
		return &seedPlan{files: []*os.File{f}, blocks: [][]seedPart{{
			{seedKey: seedKey{sha256.Sum256(b), len(b)}},
			{seedRef: seedRef{1, int64(len(b))}},
		}}}
	}
	maps := salvagePageMap(b)
	req := func(route string, limit int64) ([]byte, error) {
		if route != "/salvage/v2/pages/0/0" || limit != int64(len(maps)) {
			t.Fatal(route, limit)
		}
		return maps, nil
	}
	p := init()
	if err = p.refine(context.Background(), 0, &seedQuote{}, req, make([]byte, block)); err != nil {
		t.Fatal(err)
	}
	v := p.patches[0][0]
	if v.missing != 43 || !bytes.Equal(v.mask, []byte{4}) {
		t.Fatal(v)
	}
	out := make([]byte, len(b))
	if err = v.stage(p.files, out); err != nil {
		t.Fatal(err)
	}
	for _, wrong := range [][]byte{nil, make([]byte, 42), make([]byte, 43), make([]byte, 44)} {
		calls := 0
		err = v.complete(0, 0, sha256.Sum256(b), out, func(route string, limit int64) ([]byte, error) {
			calls++
			if route != "/salvage/v2/data/0/0/04" || limit != 43 {
				t.Fatal(route, limit)
			}
			return wrong, nil
		})
		if !errors.Is(err, errSeedMap) || calls != 1 {
			t.Fatal(err, calls)
		}
	}
	if err = v.complete(0, 0, sha256.Sum256(b), out, func(string, int64) ([]byte, error) { return b[len(b)-43:], nil }); err != nil || !bytes.Equal(b, out) {
		t.Fatal(err)
	}
	for _, bad := range []readPeer{
		func(string, int64) ([]byte, error) { return maps[1:], nil },
		func(string, int64) ([]byte, error) { return nil, fmt.Errorf("no v2 support") },
	} {
		plan := init()
		if err := plan.refine(context.Background(), 0, &seedQuote{}, bad, make([]byte, len(b))); !errors.Is(err, errSeedMap) {
			t.Fatal(err)
		}
	}
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	err = init().refine(ctx, 0, &seedQuote{}, req, make([]byte, len(b)))
	if !errors.Is(err, context.Canceled) {
		t.Fatal(err)
	}
}

func TestFineSecondAnchorAndNoBenefit(t *testing.T) {
	dir := t.TempDir()
	b := seedFixture(3 * salvagePageSize)
	p := seedPlan{}
	defer p.close()
	for i := 0; i < 2; i++ {
		f, err := os.CreateTemp(dir, "donor")
		if err != nil {
			t.Fatal(err)
		}
		p.files = append(p.files, f)
		data := make([]byte, len(b))
		if i == 1 {
			copy(data, b)
			data[0] ^= 1
		}
		if _, err = f.Write(data); err != nil {
			t.Fatal(err)
		}
	}
	p.blocks = [][]seedPart{{
		{seedRef: seedRef{1, 0}},
		{seedKey: seedKey{sha256.Sum256(b), len(b)}},
		{seedRef: seedRef{2, int64(len(b))}},
	}}
	get := func(route string, _ int64) ([]byte, error) {
		if !strings.HasSuffix(route, "/pages/0/1") {
			t.Fatal(route)
		}
		return salvagePageMap(b), nil
	}
	if err := p.refine(context.Background(), 0, &seedQuote{}, get, make([]byte, len(b))); err != nil {
		t.Fatal(err)
	}
	if patch := p.patches[0][1]; len(patch.refs) != 1 || patch.refs[0].file != 2 || patch.missing != salvagePageSize {
		t.Fatal(patch)
	}
	p.patches = nil
	p.blocks[0][2].seedRef = seedRef{1, int64(len(b))}
	var q seedQuote
	if err := p.refine(context.Background(), 0, &q, get, make([]byte, len(b))); err != nil {
		t.Fatal(err)
	}
	if len(p.patches) != 0 || q.MapBytes != 96 {
		t.Fatal(q)
	}
}
