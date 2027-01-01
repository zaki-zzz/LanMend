package main

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"os"
	"strconv"
)

// owners contains a one-based index into refs, or zero for remote data.
// The local digest covers retained bytes in order with zeroed remote slots.
type pagePatch struct {
	refs    []seedRef
	owners  []byte
	mask    []byte
	missing int
	local   [sha256.Size]byte
}

func pageID(i, j int) string             { return strconv.Itoa(i) + "/" + strconv.Itoa(j) }
func (v pagePatch) remote(page int) bool { return v.mask[page/8]&(1<<(page%8)) != 0 }

type pageAnchor struct {
	near  seedPart
	start int64
}

type pageCandidates struct {
	shared, extra []pageAnchor
}

// The closest complete chunk may have been split differently in another
// copy. Walk each side once, taking only the nearest match per file.
func (p *seedPlan) pageAnchors(parts []seedPart, j int) pageCandidates {
	var refs pageCandidates
	var farther []pageAnchor
	for _, step := range []int{-1, 1} {
		var seen [maxSeeds + 1]bool
		var offset int64
		found := 0
		for k := j + step; k >= 0 && k < len(parts) && found < len(p.files); k += step {
			offset -= int64(step * parts[min(k, k-step)].length)
			part := parts[k]
			if part.file == 0 {
				continue
			}
			closest := found == 0
			add := func(ref seedRef) {
				if seen[ref.file] {
					return
				}
				seen[ref.file] = true
				found++
				a := pageAnchor{seedPart{part.seedKey, ref}, ref.at + offset}
				switch {
				case !closest:
					farther = append(farther, a)
				case ref == part.seedRef:
					refs.shared = append(refs.shared, a)
				default:
					refs.extra = append(refs.extra, a)
				}
			}
			add(part.seedRef)
			for _, ref := range p.shifts[part.seedKey] {
				add(ref)
			}
		}
	}
	// Preserve credit for previously usable pages in either direction.
	refs.extra = append(refs.extra, farther...)
	return refs
}

// A shifted or truncated donor can cover only a subrange. Never hash stale
// buffer bytes or take part of a page.
func (v *pagePatch) take(f *os.File, ref seedRef, raw, buf, kept []byte) {
	start := int(min(int64(len(buf)), max(int64(0), -ref.at)))
	n, _ := f.ReadAt(buf[start:], max(int64(0), ref.at))
	v.retainPages(ref, raw, buf, kept, start, start+n)
}

func (v *pagePatch) retainPages(ref seedRef, raw, buf, kept []byte, start, stop int) {
	owner := byte(0)
	for k, prev := range v.owners {
		if prev != 0 {
			continue
		}
		a := k * salvagePageSize
		end := min(a+salvagePageSize, len(buf))
		if a < start || end > stop || sha256.Sum256(buf[a:end]) != [sha256.Size]byte(raw[k*sha256.Size:]) {
			continue
		}
		if owner == 0 {
			v.refs = append(v.refs, ref)
			owner = byte(len(v.refs)) // at most four alignments per file, eight files
		}
		v.owners[k] = owner
		v.missing -= copy(kept[a:end], buf[a:end])
	}
}

func (p *seedPlan) joinPages(ctx context.Context, anchors pageCandidates, key seedKey, raw, buf []byte) (pagePatch, error) {
	count := len(raw) / sha256.Size
	v := pagePatch{missing: key.length, owners: make([]byte, count), mask: make([]byte, (count+7)/8)}
	// Production supplies a full 4 MiB work block. Reuse its unused tail
	// rather than allocating up to 1 MiB per refined chunk.
	var kept []byte
	if len(buf) >= maxPiece+key.length {
		kept = buf[maxPiece : maxPiece+key.length]
		clear(kept)
		buf = buf[:maxPiece]
	} else {
		kept = make([]byte, key.length)
	}
	tried := make(map[seedRef]bool)
	// Preserve the original left/right and same-offset candidates first.
	probe := func(a pageAnchor, file int, verify bool) error {
		if err := ctx.Err(); err != nil {
			return err
		}
		ref := seedRef{file, a.start}
		if v.missing == 0 || tried[ref] {
			return nil
		}
		f := p.files[file-1]
		if verify {
			part := a.near
			if part.length == 0 || part.length > len(buf) {
				return nil
			}
			b := buf[:part.length]
			if _, err := f.ReadAt(b, part.at); err != nil || sha256.Sum256(b) != part.sum {
				return nil
			}
		}
		tried[ref] = true
		v.take(f, ref, raw, buf[:key.length], kept)
		return nil
	}
	for _, a := range anchors.shared {
		if err := probe(a, a.near.file, false); err != nil {
			return v, err
		}
	}
	for j := range p.files {
		for _, a := range anchors.shared {
			if err := probe(a, j+1, true); err != nil {
				return v, err
			}
		}
	}
	for _, a := range anchors.extra {
		if err := probe(a, a.near.file, true); err != nil {
			return v, err
		}
	}
	if err := p.bridgePages(ctx, &v, anchors, raw, buf, kept); err != nil {
		return v, err
	}
	for k, owner := range v.owners {
		if owner == 0 {
			v.mask[k/8] |= 1 << (k % 8)
		}
	}
	v.local = sha256.Sum256(kept)
	if v.missing == 0 && v.local != key.sum {
		return v, errSeedMap
	}
	return v, nil
}

func (p *seedPlan) refine(ctx context.Context, i int, q *seedQuote, get readPeer, buf []byte) error {
	parts := p.blocks[i]
	scans := 0
	var offset int64
	for j, part := range parts {
		if scans == 2 {
			break
		}
		start := offset
		offset += int64(part.length)
		if part.file != 0 || part.length <= salvagePageSize {
			continue
		}
		var refs pageCandidates
		if p.repair != nil {
			// The ledger fixes the block number. Probe this exact offset even
			// when there is no neighbouring chunk, e.g. a short final block.
			refs.shared = []pageAnchor{{near: seedPart{seedRef: seedRef{file: 1}}, start: start}}
		} else {
			refs = p.pageAnchors(parts, j)
		}
		if len(refs.shared) == 0 {
			continue
		}
		if err := ctx.Err(); err != nil {
			return err
		}
		scans++
		count := (part.length + salvagePageSize - 1) / salvagePageSize
		want := count * sha256.Size
		raw, err := get(salvagePagesRoute+"pages/"+pageID(i, j), int64(want))
		if err != nil {
			return fmt.Errorf("%w: %w", errSeedMap, err)
		}
		if len(raw) != want {
			return errSeedMap
		}
		q.MapBytes += int64(want)
		patch, err := p.joinPages(ctx, refs, part.seedKey, raw, buf)
		if err != nil {
			return err
		}
		if len(patch.refs) > 0 {
			if p.patches == nil {
				p.patches = make(map[int]map[int]pagePatch)
			}
			if p.patches[i] == nil {
				p.patches[i] = make(map[int]pagePatch)
			}
			p.patches[i][j] = patch
		}
	}
	return nil
}

// Attribute each retained page to one copy, including the short final page.
func (v pagePatch) credit(copies []int64, length int) {
	for k, owner := range v.owners {
		if owner != 0 {
			copies[v.refs[owner-1].file-1] += int64(min(salvagePageSize, length-k*salvagePageSize))
		}
	}
}

func (v pagePatch) stage(files []*os.File, b []byte) error {
	// A run stops at a change of source alignment, even within one file.
	for k := 0; k < len(v.owners); {
		owner := v.owners[k]
		start := k * salvagePageSize
		for k < len(v.owners) && v.owners[k] == owner {
			k++
		}
		end := min(k*salvagePageSize, len(b))
		if owner == 0 {
			clear(b[start:end])
			continue
		}
		ref := v.refs[owner-1]
		if _, err := files[ref.file-1].ReadAt(b[start:end], ref.at+int64(start)); err != nil {
			return errSeedChanged
		}
	}
	if sha256.Sum256(b) != v.local {
		return errSeedChanged
	}
	return nil
}

func (v pagePatch) complete(i, j int, expected [sha256.Size]byte, b []byte, get readPeer) error {
	if v.missing > 0 {
		route := salvagePagesRoute + "data/" + pageID(i, j) + "/" + hex.EncodeToString(v.mask)
		data, err := get(route, int64(v.missing))
		if err != nil {
			return err
		}
		if len(data) != v.missing {
			return errSeedMap
		}
		for k, start := 0, 0; start < len(b); k, start = k+1, start+salvagePageSize {
			if v.remote(k) {
				n := min(salvagePageSize, len(b)-start)
				copy(b[start:start+n], data[:n])
				data = data[n:]
			}
		}
	}
	if sha256.Sum256(b) != expected {
		return errSeedMap
	}
	return nil
}
