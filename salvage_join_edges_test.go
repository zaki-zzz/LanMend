package main

import (
	"bytes"
	"context"
	"crypto/sha256"
	"os"
	"testing"
)

func TestJoinEightCopiesShortTail(t *testing.T) {
	// Every donor has exactly one usable page. The final page is short.
	chunk := seedFixture((maxSeeds-1)*salvagePageSize + 43)
	anchor := []byte("already matched neighbour")
	plan := seedPlan{}
	defer plan.close()
	dir := t.TempDir()
	for j := 0; j < maxSeeds; j++ {
		f, err := os.CreateTemp(dir, "page")
		if err != nil {
			t.Fatal(err)
		}
		plan.files = append(plan.files, f)
		donor := bytes.Clone(chunk)
		for start := 0; start < len(donor); start += salvagePageSize {
			if start/salvagePageSize != j {
				donor[start] ^= 1
			}
		}
		if _, err = f.Write(append(donor, anchor...)); err != nil {
			t.Fatal(err)
		}
	}
	near := seedPart{seedKey{sha256.Sum256(anchor), len(anchor)}, seedRef{1, int64(len(chunk))}}
	ref := seedKey{sha256.Sum256(chunk), len(chunk)}
	raw := salvagePageMap(chunk)
	for _, n := range []int{len(chunk), block} {
		buf := bytes.Repeat([]byte{0x55}, n)
		v, err := plan.joinPages(context.Background(), pageCandidates{shared: []pageAnchor{{near, 0}}}, ref, raw, buf)
		if err != nil || v.missing != 0 || len(v.refs) != maxSeeds {
			t.Fatal(v, err)
		}
		credits := make([]int64, maxSeeds)
		v.credit(credits, len(chunk))
		for j, got := range credits {
			want := min(salvagePageSize, len(chunk)-j*salvagePageSize)
			if got != int64(want) {
				t.Fatal(credits)
			}
		}
		out := make([]byte, len(chunk))
		if err := v.stage(plan.files, out); err != nil || !bytes.Equal(out, chunk) {
			t.Fatal("bad stage", err)
		}
	}
}

func TestJoinTruncatedAndNegativeStarts(t *testing.T) {
	// A partial local read must never reuse stale bytes in the scratch buffer.
	buf := seedFixture(3*salvagePageSize + 7)
	raw := salvagePageMap(buf)
	v := pagePatch{owners: make([]byte, 4), missing: len(buf)}
	kept := make([]byte, len(buf))
	f, err := os.CreateTemp(t.TempDir(), "part")
	if err != nil {
		t.Fatal(err)
	}
	defer f.Close()
	if _, err := f.Write(buf[5 : len(buf)-1]); err != nil {
		t.Fatal(err)
	}
	v.take(f, seedRef{1, -5}, raw, bytes.Clone(buf), kept)
	if !bytes.Equal(v.owners, []byte{0, 1, 1, 0}) || v.missing != salvagePageSize+7 {
		t.Fatal(v)
	}
}
