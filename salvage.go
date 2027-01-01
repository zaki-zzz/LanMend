package main

import (
	"context"
	"crypto/sha256"
	"database/sql"
	"encoding/hex"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strconv"
)

const maxSeeds = 8

var errSeeds = errors.New("select 1 to 8 regular local copies outside the checkpoints, up to 256 GiB combined")
var errBudget = errors.New("recovery exceeds the approved payload or targets another file")

type seedQuote struct {
	Receipt
	Checkpoint int64
	Copies     []int64
	MapBytes   int64
}

type seedSelection struct {
	paths  []string
	quote  seedQuote
	fine   bool
	repair bool
}

type seedRef struct {
	file int // one-based, zero means remote
	at   int64
}

type seedPart struct {
	seedKey
	seedRef
}

// Files are scanned in order. Remember the first hit and the last file
// seen, so even repeated chunks contribute at most one offset per file.
type seedHit struct {
	at          int64
	first, last uint8
}

func (h seedHit) ref() seedRef { return seedRef{int(h.first), h.at} }

type seedPlan struct {
	files   []*os.File
	blocks  [][]seedPart              // nil entry reserves a verified checkpoint
	patches map[int]map[int]pagePatch // block then FastCDC chunk
	shifts  map[seedKey][]seedRef     // fine planning only, different offsets
	repair  *checkpointRepair
}

type readPeer func(string, int64) ([]byte, error)

func (p *seedPlan) close() {
	for _, f := range p.files {
		f.Close()
	}
}

func (p *seedPlan) index(ctx context.Context, paths []string, roots ...*os.Root) (map[seedKey]seedHit, error) {
	if len(paths) == 0 || len(paths) > maxSeeds {
		return nil, errSeeds
	}
	index := make(map[seedKey]seedHit)
	var total int64
	buf := make([]byte, block)
	for j, path := range paths {
		parent, err := os.Stat(filepath.Dir(path))
		if err != nil {
			return nil, errSeeds
		}
		for _, root := range roots {
			if root == nil {
				continue
			}
			st, e := root.Stat(".")
			if e != nil || os.SameFile(parent, st) {
				return nil, errSeeds
			}
		}
		f, err := regular(path)
		if err != nil {
			return nil, errSeeds
		}
		p.files = append(p.files, f)
		st, err := f.Stat()
		if err != nil || st.Size() < 0 || st.Size() > (1<<38)-total {
			return nil, errSeeds
		}
		total += st.Size()
		put := func(key seedKey, at int64) {
			file := uint8(j + 1)
			hit, exists := index[key]
			if !exists {
				index[key] = seedHit{at, file, file}
			} else if p.shifts != nil && hit.last != file {
				hit.last = file
				index[key] = hit
				if hit.at != at {
					p.shifts[key] = append(p.shifts[key], seedRef{j + 1, at})
				}
			}
		}
		for pos := int64(0); pos < st.Size(); pos += block {
			if err := ctx.Err(); err != nil {
				return nil, err
			}
			b := buf[:min(int64(block), st.Size()-pos)]
			if _, err = f.ReadAt(b, pos); err != nil {
				return nil, errSeedChanged
			}
			put(seedKey{sha256.Sum256(b), len(b)}, pos)
			at := pos
			for _, k := range chunkKeys(b) {
				put(k, at)
				at += int64(k.length)
			}
		}
	}
	return index, nil
}

// A matching interior chunk suggests an offset for neighboring chunks that
// were split differently at the checkpoint boundary. Verify each suggestion
// independently. Limit probes to the outermost two distinct alignments.
func (p *seedPlan) locate(keys []seedKey, index map[seedKey]seedHit, buf []byte) []seedPart {
	parts := make([]seedPart, len(keys))
	var first, last seedRef
	var pos int64
	for i, k := range keys {
		ref := index[k].ref()
		parts[i] = seedPart{k, ref}
		if ref.file != 0 {
			last = seedRef{ref.file, ref.at - pos}
			if first.file == 0 {
				first = last
			}
		}
		pos += int64(k.length)
	}
	for j, anchor := range []seedRef{first, last} {
		if anchor.file == 0 || (j == 1 && first == last) {
			break
		}
		at := anchor.at
		for i, k := range keys {
			if parts[i].file == 0 && at >= 0 {
				b := buf[:k.length]
				if _, err := p.files[anchor.file-1].ReadAt(b, at); err == nil && sha256.Sum256(b) == k.sum {
					parts[i].seedRef = seedRef{anchor.file, at}
				}
			}
			at += int64(k.length)
		}
	}
	return parts
}

func (p *seedPlan) prepare(ctx context.Context, db *sql.DB, path string, m Manifest, opts receiveOptions, src *os.Root, get readPeer) error {
	dst, err := registeredRoot(ctx, db, path, m.Sum)
	if err != nil {
		return err
	}
	if dst != nil {
		defer dst.Close()
		if src != nil {
			a, e := src.Stat(".")
			b, f := dst.Stat(".")
			if e != nil || f != nil || os.SameFile(a, b) {
				return errSameDestination
			}
		}
	}
	if opts.seeds.repair {
		return p.planRepair(ctx, m, opts, src, dst, get)
	}
	if opts.seeds.fine && len(opts.seeds.paths) > 1 {
		p.shifts = make(map[seedKey][]seedRef)
		defer func() { p.shifts = nil }()
	}
	index, err := p.index(ctx, opts.seeds.paths, src, dst)
	if err != nil {
		return err
	}
	q := seedQuote{Receipt: Receipt{Sum: m.Sum}, Copies: make([]int64, len(p.files))}
	p.blocks = make([][]seedPart, len(m.Blocks))
	buf := make([]byte, block)
	var continuation seedRef
	for i, sum := range m.Blocks {
		if err := ctx.Err(); err != nil {
			return err
		}
		n := pieceAt(m, i).size
		name := strconv.Itoa(i)
		if (dst != nil && oldBlock(dst, name, n, sum) != nil) || (src != nil && oldBlock(src, name, n, sum) != nil) {
			q.Checkpoint += n
			continuation = seedRef{}
			continue
		}
		raw, err := hex.DecodeString(sum)
		if err != nil || len(raw) != 32 {
			return errSeedMap
		}
		whole := seedKey{[32]byte(raw), int(n)}
		hit, ok := index[whole]
		ref := hit.ref()
		// A shifted run may continue through a 4 MiB boundary, including a
		// final fragment too short to contain a FastCDC anchor of its own.
		if !ok && continuation.file != 0 {
			b := buf[:n]
			if _, e := p.files[continuation.file-1].ReadAt(b, continuation.at); e == nil && sha256.Sum256(b) == whole.sum {
				ref, ok = continuation, true
			}
		}
		if ok {
			p.blocks[i] = []seedPart{{whole, ref}}
		} else {
			data, err := get(salvageRoute+"map/"+name, maxMap)
			if err != nil {
				return fmt.Errorf("%w: %w", errSeedMap, err)
			}
			q.MapBytes += int64(len(data))
			keys, err := decodeMap(data, int(n))
			if err != nil {
				return err
			}
			p.blocks[i] = p.locate(keys, index, buf)
			if opts.seeds.fine {
				if err := p.refine(ctx, i, &q, get, buf); err != nil {
					return err
				}
			}
		}
		tail := p.blocks[i][len(p.blocks[i])-1]
		continuation = seedRef{tail.file, tail.at + int64(tail.length)}
		for j, part := range p.blocks[i] {
			if patch, ok := p.patches[i][j]; ok {
				q.Received += int64(patch.missing)
				patch.credit(q.Copies, part.length)
			} else if part.file == 0 {
				q.Received += int64(part.length)
			} else {
				q.Copies[part.file-1] += int64(part.length)
			}
		}
	}
	q.Reused = m.Size - q.Received
	opts.seeds.quote = q
	if err := ctx.Err(); err != nil {
		return err
	}
	return opts.review(ctx, q.Receipt)
}

// Called only if the normal checkpoint reader has no verified block.
// Donor changes cannot expand the reviewed mask or trigger a full retry.
func (p *seedPlan) load(ctx context.Context, i int, get readPeer) ([]byte, int64, error) {
	if p.repair != nil {
		return p.loadRepair(ctx, i, get)
	}
	return p.loadParts(ctx, i, get)
}

func (p *seedPlan) loadParts(ctx context.Context, i int, get readPeer) ([]byte, int64, error) {
	parts := p.blocks[i]
	if len(parts) == 0 {
		return nil, 0, errCacheChanged
	}
	var mask uint64
	var size, missing, pageBytes int
	patches := p.patches[i]
	for j, part := range parts {
		size += part.length
		if patch, ok := patches[j]; ok {
			pageBytes += patch.missing
		} else if part.file == 0 {
			mask |= uint64(1) << j
			missing += part.length
		}
	}
	out := make([]byte, size)
	pos := 0
	for j, part := range parts {
		if err := ctx.Err(); err != nil {
			return nil, 0, err
		}
		if patch, ok := patches[j]; ok {
			if err := patch.stage(p.files, out[pos:pos+part.length]); err != nil {
				return nil, 0, err
			}
		} else if part.file != 0 {
			b := out[pos : pos+part.length]
			if _, err := p.files[part.file-1].ReadAt(b, part.at); err != nil || sha256.Sum256(b) != part.sum {
				return nil, 0, errSeedChanged
			}
		}
		pos += part.length
	}
	if len(patches) != 0 {
		pos = 0
		for j, part := range parts {
			if patch, ok := patches[j]; ok {
				if err := ctx.Err(); err != nil {
					return nil, 0, err
				}
				if err := patch.complete(i, j, part.sum, out[pos:pos+part.length], get); err != nil {
					return nil, 0, err
				}
			}
			pos += part.length
		}
	}
	if mask != 0 {
		data, err := get(salvageRoute+"data/"+strconv.Itoa(i)+"/"+strconv.FormatUint(mask, 16), int64(missing))
		if err != nil {
			return nil, 0, err
		}
		if len(data) != missing {
			return nil, 0, errSeedMap
		}
		pos = 0
		for j, part := range parts {
			if part.file == 0 && mask&(uint64(1)<<j) != 0 {
				if sha256.Sum256(data[:part.length]) != part.sum {
					return nil, 0, errSeedMap
				}
				copy(out[pos:], data[:part.length])
				data = data[part.length:]
			}
			pos += part.length
		}
	}
	return out, int64(size - missing - pageBytes), nil
}
