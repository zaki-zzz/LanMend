package main

import (
	"bytes"
	"crypto/sha3"
	"errors"
	"testing"
)

func TestBridgeEndRelative(t *testing.T) {
	const page, far = salvagePageSize, 1<<20 + 37
	chunk := sha3.SumSHAKE256([]byte("end relative"), 5*page+73)
	a := bytes.Clone(chunk)
	a[17] ^= 1
	a[page+17] ^= 1
	a[len(a)-1] ^= 1
	// A ends in the marker used by bridgePlan. Only its length matches B.
	tail := make([]byte, len("neighbour in A only"))
	for _, tc := range []struct {
		name        string
		left, right int
	}{
		{"one byte beyond window", 0, bridgeRadius + 1},
		{"longer B", 37, far + 37},
		{"shorter B", far + 37, 37},
	} {
		t.Run(tc.name, func(t *testing.T) {
			b := append(make([]byte, tc.right), chunk...)
			b = append(b, tail...)
			v, files := bridgePlan(t, chunk, a, b, tc.left)
			out := make([]byte, len(chunk))
			if err := v.stage(files, out); err != nil || v.missing != 0 || !bytes.Equal(out, chunk) {
				t.Fatalf("missing %d, staging error %v", v.missing, err)
			}
			if _, err := files[1].WriteAt(a[:page], int64(tc.right)); err != nil {
				t.Fatal(err)
			}
			if err := v.stage(files, out); !errors.Is(err, errSeedChanged) {
				t.Fatalf("donor changed after preview: %v", err)
			}
			b[tc.right+page+17] ^= 1
			v, _ = bridgePlan(t, chunk, a, b, tc.left)
			if v.missing != page || !v.remote(1) {
				t.Fatalf("credited a damaged page: %x", v.mask)
			}
		})
	}
}

func TestBridgeEndRejectsBadHints(t *testing.T) {
	const page, far = salvagePageSize, 3 * bridgeRadius
	chunk := sha3.SumSHAKE256([]byte("end controls"), 3*page)
	a := bytes.Clone(chunk)
	a[0] ^= 1
	key := chunk[page : 2*page]
	for _, tc := range []struct {
		name string
		edit func([]byte) []byte
	}{
		{"extra suffix byte", func(b []byte) []byte { return append(b, 1) }},
		{"damaged key", func(b []byte) []byte { b[far+page] ^= 1; return b }},
		{"ambiguous in chunk", func(b []byte) []byte { copy(b[far+2*page:], key); return b }},
		{"ambiguous in window", func(b []byte) []byte {
			copy(b[page:], key)
			copy(b[2*page:], key)
			return b
		}},
		{"unique window takes priority", func(b []byte) []byte { copy(b[page:], key); return b }},
	} {
		t.Run(tc.name, func(t *testing.T) {
			b := append(make([]byte, far), chunk...)
			b = append(b, make([]byte, len("neighbour in A only"))...)
			v, _ := bridgePlan(t, chunk, a, tc.edit(b), 0)
			if v.missing != page || !v.remote(0) {
				t.Fatalf("wrong page credit: %x", v.mask)
			}
		})
	}
}

func TestBridgeEndBeforeFileStart(t *testing.T) {
	const page, far = salvagePageSize, 3 * bridgeRadius
	chunk := sha3.SumSHAKE256([]byte("truncated at front"), 5*page)
	a := bytes.Clone(chunk)
	a[page] ^= 1
	// B has the key and every missing page, but lacks the first byte of
	// the chunk. Never turn its incomplete extent into a full read.
	b := append(bytes.Clone(chunk[1:]), make([]byte, len("neighbour in A only"))...)
	v, _ := bridgePlan(t, chunk, a, b, far)
	if v.missing != page || !v.remote(1) {
		t.Fatalf("credited a partial candidate: %x", v.mask)
	}
}
