package main

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"os"
	"strconv"
)

// The quote pins one donor alignment and the bytes of every retained page.
// Omit downloaded pages from the local fingerprint by zeroing those ranges.
type pagePatch struct {
	seedRef
	mask    []byte
	missing int
	local   [sha256.Size]byte
}

func pageID(i, j int) string             { return strconv.Itoa(i) + "/" + strconv.Itoa(j) }
func (v pagePatch) remote(page int) bool { return v.mask[page/8]&(1<<(page%8)) != 0 }

// A whole matching chunk on either side gives a *candidate* alignment.
// Reset the search at each block. Duplicate alignments need only one read.
func pageAnchors(parts []seedPart, j int) []seedRef {
	var refs []seedRef
	var offset int64
	for k := j - 1; k >= 0; k-- {
		offset += int64(parts[k].length)
		if parts[k].file != 0 {
			refs = append(refs, seedRef{parts[k].file, parts[k].at + offset})
			break
		}
	}
	offset = 0
	for k := j + 1; k < len(parts); k++ {
		offset += int64(parts[k-1].length)
		if parts[k].file != 0 {
			ref := seedRef{parts[k].file, parts[k].at - offset}
			if len(refs) == 0 || refs[0] != ref {
				refs = append(refs, ref)
			}
			break
		}
	}
	return refs
}

func (p *seedPlan) refine(ctx context.Context, i int, q *seedQuote, get readPeer, buf []byte) error {
	parts := p.blocks[i]
	scans := 0
	for j, part := range parts {
		if scans == 2 {
			break
		}
		if part.file != 0 || part.length <= salvagePageSize {
			continue
		}
		refs := pageAnchors(parts, j)
		if len(refs) == 0 {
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
		best := pagePatch{missing: part.length}
		for _, ref := range refs {
			if err := ctx.Err(); err != nil {
				return err
			}
			v := pagePatch{seedRef: ref, mask: make([]byte, (count+7)/8)}
			b := buf[:part.length]
			// A donor can be shorter or shifted in either direction. Only
			// complete pages inside the bytes actually read are candidates.
			start := int(min(int64(len(b)), max(int64(0), -ref.at)))
			n, _ := p.files[ref.file-1].ReadAt(b[start:], max(int64(0), ref.at))
			for k := 0; k < count; k++ {
				a := k * salvagePageSize
				end := min(a+salvagePageSize, len(b))
				page := b[a:end]
				if a < start || end > start+n || sha256.Sum256(page) != [sha256.Size]byte(raw[k*sha256.Size:]) {
					v.mask[k/8] |= 1 << (k % 8)
					v.missing += len(page)
					clear(page)
				}
			}
			if v.missing < best.missing {
				v.local = sha256.Sum256(b)
				if v.missing == 0 && v.local != part.sum {
					return errSeedMap
				}
				best = v
			}
		}
		if best.file != 0 {
			if p.patches == nil {
				p.patches = make(map[int]map[int]pagePatch)
			}
			if p.patches[i] == nil {
				p.patches[i] = make(map[int]pagePatch)
			}
			p.patches[i][j] = best
		}
	}
	return nil
}

func (v pagePatch) stage(files []*os.File, b []byte) error {
	// Re-read one contiguous span per local run. No remote bytes are
	// requested until all retained data for this block have been checked.
	for start := 0; start < len(b); {
		end := min(start+salvagePageSize, len(b))
		if v.remote(start / salvagePageSize) {
			clear(b[start:end])
		} else {
			for end < len(b) && !v.remote(end/salvagePageSize) {
				end = min(end+salvagePageSize, len(b))
			}
			if _, err := files[v.file-1].ReadAt(b[start:end], v.at+int64(start)); err != nil {
				return errSeedChanged
			}
		}
		start = end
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
