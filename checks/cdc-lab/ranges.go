package main

import (
	"fmt"
	"os"
	"sort"
)

// A span maps target [lo, hi) to verified basis bytes starting at offset.
type span struct{ lo, hi, offset int }
type identity struct {
	hash   [32]byte
	length int
}

func matches(target, basis []piece, fixed bool) []span {
	var hits []span
	index := make(map[identity]int)
	if !fixed {
		for _, q := range basis {
			key := identity{q.hash, q.length}
			if _, ok := index[key]; !ok {
				index[key] = q.offset
			}
		}
	}
	for i, p := range target {
		offset, ok := index[identity{p.hash, p.length}]
		if fixed && i < len(basis) {
			q := basis[i]
			ok = q.offset == p.offset && q.hash == p.hash && q.length == p.length
			offset = q.offset
		}
		if ok {
			hits = append(hits, span{p.offset, p.offset + p.length, offset})
		}
	}
	return hits
}

// Clip overlaps in target space, advancing the basis offset by the same amount.
// Missing intervals are filled from the source only once during reconstruction.
func union(hits []span) []span {
	sort.SliceStable(hits, func(i, j int) bool { return hits[i].lo < hits[j].lo })
	result := make([]span, 0, len(hits))
	cursor := 0
	for _, s := range hits {
		if s.hi <= cursor {
			continue
		}
		if s.lo < cursor {
			s.offset += cursor - s.lo
			s.lo = cursor
		}
		result = append(result, s)
		cursor = s.hi
	}
	return result
}

func assemble(src, basis, out *os.File, length int64, r *result) error {
	methods := []string{r.Method}
	if r.Method == "fineUnion" {
		methods = []string{"fixed4MiB", "fastcdc", "aligned4KiB"}
	}
	if r.Method == "union" {
		methods = []string{"fixed4MiB", "fastcdc"}
	}
	var hits []span
	for _, method := range methods {
		if method != "fixed4MiB" && method != "fastcdc" && method != "aligned4KiB" {
			return fmt.Errorf("unknown method %q", method)
		}
		a, err := chunks(src, method)
		if err != nil {
			return err
		}
		b, err := chunks(basis, method)
		if err != nil {
			return err
		}
		r.SourceChunks += len(a)
		r.BasisChunks += len(b)
		if method == "aligned4KiB" {
			unique := map[identity]bool{}
			for _, piece := range b {
				unique[identity{piece.hash, piece.length}] = true
			}
			r.FineBlocks = len(b)
			r.FineUnique = len(unique)
		}
		hits = append(hits, matches(a, b, method == "fixed4MiB")...)
	}
	var cursor int64
	for _, s := range union(hits) {
		gap := int64(s.lo) - cursor
		if err := copyN(out, src, cursor, gap); err != nil {
			return err
		}
		r.Literal += gap
		n := int64(s.hi - s.lo)
		if err := copyN(out, basis, int64(s.offset), n); err != nil {
			return err
		}
		r.Reused += n
		cursor = int64(s.hi)
	}
	r.Literal += length - cursor
	return copyN(out, src, cursor, length-cursor)
}

func compare(source, basis string) (row, error) {
	var rec row
	var err error
	dir, err := os.MkdirTemp("", "cdc-compare-")
	if err != nil {
		return rec, err
	}
	defer os.RemoveAll(dir)
	a, err := os.Stat(source)
	if err != nil {
		return rec, err
	}
	b, err := os.Stat(basis)
	if err != nil {
		return rec, err
	}
	if !a.Mode().IsRegular() || !b.Mode().IsRegular() {
		return rec, fmt.Errorf("regular files required")
	}
	rec.SourceBytes = a.Size()
	rec.BasisBytes = b.Size()
	rec.SourceSHA, err = digest(source)
	if err != nil {
		return rec, err
	}
	rec.BasisSHA, err = digest(basis)
	if err != nil {
		return rec, err
	}
	for _, m := range []string{"fixed4MiB", "fastcdc", "union", "fineUnion"} {
		r, err := model(source, basis, dir+"/assembled", m, rec.SourceSHA)
		if err != nil {
			return rec, err
		}
		rec.Results = append(rec.Results, r)
	}
	return rec, nil
}
