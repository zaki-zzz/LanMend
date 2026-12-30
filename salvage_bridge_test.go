package main

import (
	"bytes"
	"context"
	"crypto/sha256"
	"crypto/sha3"
	"errors"
	"os"
	"testing"
)

// A supplies the only intact neighbour. B is the entire unanchored file.
func bridgePlan(t *testing.T, chunk, a, b []byte, start int) (pagePatch, []*os.File) {
	t.Helper()
	marker := []byte("neighbour in A only")
	plan := seedPlan{}
	dir := t.TempDir()
	t.Cleanup(plan.close)
	first := append(make([]byte, start), a...)
	for _, data := range [][]byte{append(first, marker...), b} {
		f, err := os.CreateTemp(dir, "copy")
		if err != nil {
			t.Fatal(err)
		}
		plan.files = append(plan.files, f)
		if _, err := f.Write(data); err != nil {
			t.Fatal(err)
		}
	}
	near := seedPart{seedKey{sha256.Sum256(marker), len(marker)}, seedRef{1, int64(start + len(a))}}
	anchors := pageCandidates{shared: []pageAnchor{{near, int64(start)}}}
	key := seedKey{sha256.Sum256(chunk), len(chunk)}
	v, err := plan.joinPages(context.Background(), anchors, key, salvagePageMap(chunk), make([]byte, block))
	if err != nil {
		t.Fatal(err)
	}
	return v, plan.files
}

func TestBridgeWindowAtShiftedSource(t *testing.T) {
	const page, limit = salvagePageSize, 128 << 10
	chunk := sha3.SumSHAKE256([]byte("bridge window"), 3*page)
	a := bytes.Clone(chunk)
	a[3] ^= 1
	for _, tc := range []struct {
		name                    string
		startA, startB, missing int
	}{
		{"left edge", limit, 0, 0},
		{"right edge", 57, 57 + limit, 0},
		{"before window", limit + 1, 0, page},
		{"after window", 57, 58 + limit, page},
		{"clamped at file start", 0, limit + 1, page},
	} {
		t.Run(tc.name, func(t *testing.T) {
			b := append(make([]byte, tc.startB), chunk...)
			v, files := bridgePlan(t, chunk, a, b, tc.startA)
			if v.missing != tc.missing || v.remote(0) != (tc.missing != 0) {
				t.Fatalf("missing %d, want %d, mask %x", v.missing, tc.missing, v.mask)
			}
			if tc.missing != 0 {
				return
			}
			out := make([]byte, len(chunk))
			if err := v.stage(files, out); err != nil || !bytes.Equal(out, chunk) {
				t.Fatal("wrong reconstruction", err)
			}
			if _, err := files[1].WriteAt(a[:page], int64(tc.startB)); err != nil {
				t.Fatal(err)
			}
			if err := v.stage(files, out); !errors.Is(err, errSeedChanged) {
				t.Fatalf("changed B accepted after review: %v", err)
			}
		})
	}
}

func TestBridgeRejectsAmbiguousPage(t *testing.T) {
	const page = salvagePageSize
	chunk := sha3.SumSHAKE256([]byte("bridge ambiguity"), 3*page)
	clear(chunk[page : 2*page])
	chunk[page-1], chunk[2*page] = 1, 1
	a := bytes.Clone(chunk)
	a[2] ^= 1
	// B contains the needed first page in all three cases. Extending the
	// middle zero run by a single byte creates two overlapping matches.
	for _, n := range []int{page, page + 1, 2 * page} {
		b := append(bytes.Clone(chunk[:page]), make([]byte, n)...)
		b = append(b, chunk[2*page:]...)
		v, _ := bridgePlan(t, chunk, a, b, 0)
		if v.remote(0) != (n > page) {
			t.Fatalf("%d-byte run, mask %x", n, v.mask)
		}
	}
}

func TestBridgeOnlyCreditsVerifiedPages(t *testing.T) {
	const page = salvagePageSize
	chunk := sha3.SumSHAKE256([]byte("bridge page checks"), 3*page+37)
	a, b := bytes.Clone(chunk), bytes.Clone(chunk)
	a[0] ^= 1
	a[2*page] ^= 1
	b[0] ^= 1
	// The retained middle page matches B, but both inputs lack page zero.
	v, _ := bridgePlan(t, chunk, a, b, 0)
	credits := make([]int64, 2)
	v.credit(credits, len(chunk))
	if v.missing != page || !v.remote(0) || credits[0] != page+37 || credits[1] != page {
		t.Fatalf("wrong mask %x or source credits %v", v.mask, credits)
	}
	// A's short tail alone cannot establish B's alignment.
	a[page] ^= 1
	v, _ = bridgePlan(t, chunk, a, chunk, 0)
	if v.missing != 3*page || v.remote(3) {
		t.Fatalf("unexpected short-page alignment, mask %x", v.mask)
	}
}

func TestBridgeTruncatedCopyAndTiedPages(t *testing.T) {
	const page = salvagePageSize
	chunk := sha3.SumSHAKE256([]byte("bridge truncated"), 5*page)
	a, b := bytes.Clone(chunk), bytes.Clone(chunk[page:])
	a[0] ^= 1
	a[2*page] ^= 1
	// The two retained pages nearest the missing middle are 1 and 3.
	// B starts at target page 1. It can supply page 2 only via the lower tie.
	b[2*page] ^= 1
	v, files := bridgePlan(t, chunk, a, b, 0)
	out := bytes.Repeat([]byte{0xff}, len(chunk))
	want := bytes.Clone(chunk)
	clear(want[:page])
	if err := v.stage(files, out); err != nil || v.missing != page || !v.remote(0) || !bytes.Equal(out, want) {
		t.Fatalf("truncated donor, mask %x, error %v", v.mask, err)
	}
}
