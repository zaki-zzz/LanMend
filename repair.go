package main

import (
	"context"
	"crypto/sha256"
	"fmt"
	"os"
	"strconv"
)

// The root is owned by receiveWith. Only the planner and active workers
// open individual files. Never pin one handle or a data buffer per block.
type checkpointRepair struct {
	src *os.Root
	m   Manifest
}

func (p *seedPlan) planRepair(ctx context.Context, m Manifest, opts receiveOptions, src, dst *os.Root, get readPeer) error {
	if src == nil {
		return errNoCheckpoint
	}
	p.repair = &checkpointRepair{src, m}
	p.blocks = make([][]seedPart, len(m.Blocks))
	q := seedQuote{Receipt: Receipt{Sum: m.Sum}, Copies: []int64{}}
	buf := make([]byte, block)
	for i, sum := range m.Blocks {
		if err := ctx.Err(); err != nil {
			return err
		}
		n := pieceAt(m, i).size
		name := strconv.Itoa(i)
		if dst != nil && oldBlock(dst, name, n, sum) != nil {
			q.Checkpoint += n
			continue
		}
		f := openSavedBlock(src, name, n)
		if f == nil {
			// Empty (remote) is distinct from nil (a verified local block).
			p.blocks[i] = []seedPart{}
			q.Received += n
			continue
		}
		err := p.inspectSaved(ctx, i, f, buf[:n], &q, get)
		f.Close()
		if err != nil {
			return err
		}
	}
	if err := ctx.Err(); err != nil {
		return err
	}
	q.Reused = m.Size - q.Received
	if q.Reused == 0 {
		return errNoReuse
	}
	opts.seeds.quote = q
	return opts.review(ctx, q.Receipt)
}

func (p *seedPlan) inspectSaved(ctx context.Context, i int, f *os.File, buf []byte, q *seedQuote, get readPeer) error {
	if _, err := f.ReadAt(buf, 0); err != nil {
		return errCacheChanged
	}
	if digest(buf) == p.repair.m.Blocks[i] {
		q.Checkpoint += int64(len(buf))
		return nil
	}
	raw, err := get(salvageRoute+"map/"+strconv.Itoa(i), maxMap)
	if err != nil {
		return fmt.Errorf("%w: %w", errSeedMap, err)
	}
	q.MapBytes += int64(len(raw))
	keys, err := decodeMap(raw, len(buf))
	if err != nil {
		return err
	}
	parts := make([]seedPart, len(keys))
	pos := 0
	for j, k := range keys {
		parts[j].seedKey = k
		if sha256.Sum256(buf[pos:pos+k.length]) == k.sum {
			parts[j].seedRef = seedRef{file: 1, at: int64(pos)}
		}
		pos += k.length
	}
	p.blocks[i] = parts
	// Use the existing page and selection formats with a block-local
	// coordinate system. Never expose the path or upload a local digest.
	p.files = []*os.File{f}
	err = p.refine(ctx, i, q, get, buf)
	p.files = nil
	if err != nil {
		return err
	}
	for j, part := range parts {
		if patch, ok := p.patches[i][j]; ok {
			q.Received += int64(patch.missing)
		} else if part.file == 0 {
			q.Received += int64(part.length)
		}
	}
	return nil
}

func (p *seedPlan) loadRepair(ctx context.Context, i int, get readPeer) ([]byte, int64, error) {
	if err := ctx.Err(); err != nil {
		return nil, 0, err
	}
	if p.blocks[i] == nil {
		return nil, 0, errCacheChanged
	}
	name := strconv.Itoa(i)
	n := pieceAt(p.repair.m, i).size
	if len(p.blocks[i]) == 0 {
		data, err := get("/block/"+name, n)
		return data, 0, err
	}
	f := openSavedBlock(p.repair.src, name, n)
	if f == nil {
		return nil, 0, errCacheChanged
	}
	defer f.Close()
	worker := *p
	worker.files = []*os.File{f}
	return worker.loadParts(ctx, i, get)
}
