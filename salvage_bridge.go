package main

import (
	"bytes"
	"context"
	"io"
	"os"
)

const bridgeRadius = 128 << 10

// Return the chunk-relative and absolute positions of the retained full
// page nearest the middle. A short tail cannot serve as a search key.
func (v *pagePatch) bridgePage(length int) (int, int64, bool) {
	full := length / salvagePageSize
	mid := full / 2
	for d := 0; d < full; d++ {
		for _, k := range [2]int{mid - d, mid + d} {
			if k < 0 || k >= full || v.owners[k] == 0 {
				continue
			}
			pos := k * salvagePageSize
			ref := v.refs[v.owners[k]-1]
			return pos, ref.at + int64(pos), true
		}
	}
	return 0, 0, false
}

// Only position the read. take checks each page against the sender's map.
func bridgeStart(f *os.File, centre int64, page []byte, scratch []byte) (int64, bool) {
	start := max(int64(0), centre-bridgeRadius)
	size := centre - start + bridgeRadius + int64(len(page))
	window := scratch[:size]
	n, err := f.ReadAt(window, start)
	if err != nil && err != io.EOF {
		return 0, false
	}
	window = window[:n]
	i := bytes.Index(window, page)
	if i < 0 || bytes.Contains(window[i+1:], page) {
		return 0, false
	}
	return start + int64(i), true
}

func (p *seedPlan) bridgePages(ctx context.Context, v *pagePatch, anchors pageCandidates, raw, buf, kept []byte) error {
	if v.missing == 0 || len(v.refs) == 0 || len(p.files) < 2 {
		return nil
	}
	pos, centre, ok := v.bridgePage(len(kept))
	if !ok {
		return nil
	}
	var anchored [maxSeeds + 1]bool
	for _, list := range [][]pageAnchor{anchors.shared, anchors.extra} {
		for _, a := range list {
			anchored[a.near.file] = true
		}
	}
	for _, ref := range v.refs {
		anchored[ref.file] = true
	}
	page := kept[pos : pos+salvagePageSize]
	for j, f := range p.files {
		if anchored[j+1] || v.missing == 0 {
			continue
		}
		if err := ctx.Err(); err != nil {
			return err
		}
		const window = 2*bridgeRadius + salvagePageSize
		if len(buf) < window {
			buf = make([]byte, window)
		}
		at, found := bridgeStart(f, centre, page, buf)
		if !found {
			continue
		}
		if err := ctx.Err(); err != nil {
			return err
		}
		v.take(f, seedRef{j + 1, at - int64(pos)}, raw, buf[:len(kept)], kept)
	}
	return nil
}
