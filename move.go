package main

import (
	"context"
	"database/sql"
	"errors"
	"os"
	"path/filepath"
	"strconv"
)

var (
	errSameDestination = errors.New("choose a different destination or use resume")
	errNoCheckpoint    = errors.New("no checkpoint for this file at the selected path")
	errCacheChanged    = errors.New("a saved block changed after review; check the transfer again")
	errNoReuse         = errors.New("no verified blocks to reuse; ordinary receive is available")
	errPlanOnly        = errors.New("preview complete")
)

// Only receiver-selected paths and the full-file digest address the ledger.
// The peer cannot supply a path. Never create a cache while preparing a quote.
func registeredRoot(ctx context.Context, db *sql.DB, path, hash string) (*os.Root, error) {
	var nonce string
	err := db.QueryRowContext(ctx, "SELECT nonce FROM staging WHERE path=? AND hash=?", path, hash).Scan(&nonce)
	if errors.Is(err, sql.ErrNoRows) {
		return nil, nil
	}
	if err != nil {
		return nil, err
	}
	if !filepath.IsLocal(nonce) || filepath.Base(nonce) != nonce || nonce == "." {
		return nil, errors.New("invalid cache")
	}
	name := filepath.Join(filepath.Dir(path), ".relay-"+nonce)
	st, err := os.Lstat(name)
	if os.IsNotExist(err) {
		return nil, nil
	}
	if err != nil {
		return nil, err
	}
	if !st.IsDir() {
		return nil, errors.New("unsafe staging directory")
	}
	root, err := os.OpenRoot(name)
	if err != nil {
		return nil, err
	}
	now, err := root.Stat(".")
	if err != nil || !os.SameFile(st, now) {
		root.Close()
		return nil, errCacheChanged
	}
	return root, nil
}

// The bitmap, not just the total, binds the transfer to the reviewed set.
// Each worker gets a distinct index exactly once. A block that was local at
// review time can never turn into an extra request, even after a disk error.
type blockPlan []bool

func (p blockPlan) allows(index int) bool { return p == nil || p[index] }

func planFrom(ctx context.Context, db *sql.DB, from, path string, m Manifest, review func(context.Context, Receipt) error) (previousVersions, blockPlan, error) {
	if review == nil {
		return nil, nil, errors.New("missing review")
	}
	src, err := registeredRoot(ctx, db, from, m.Sum)
	if err != nil {
		return nil, nil, err
	}
	if src == nil {
		return nil, nil, errNoCheckpoint
	}
	keep := false
	defer func() {
		if !keep {
			src.Close()
		}
	}()
	dst, err := registeredRoot(ctx, db, path, m.Sum)
	if err != nil {
		return nil, nil, err
	}
	if dst != nil {
		defer dst.Close()
		a, e := src.Stat(".")
		b, f := dst.Stat(".")
		if e != nil || f != nil || os.SameFile(a, b) {
			return nil, nil, errSameDestination
		}
	}
	quote := Receipt{Sum: m.Sum}
	missing := make(blockPlan, len(m.Blocks))
	for i, sum := range m.Blocks {
		if err := ctx.Err(); err != nil {
			return nil, nil, err
		}
		name := strconv.Itoa(i)
		n := min(int64(block), m.Size-int64(i)*block)
		if (dst != nil && oldBlock(dst, name, n, sum) != nil) || oldBlock(src, name, n, sum) != nil {
			quote.Reused += n
		} else {
			missing[i] = true
			quote.Received += n
		}
	}
	if quote.Reused == 0 {
		return nil, nil, errNoReuse
	}
	if err := ctx.Err(); err != nil {
		return nil, nil, err
	}
	if err := review(ctx, quote); err != nil {
		return nil, nil, err
	}
	keep = true
	return previousVersions{src}, missing, nil
}

func moveReview(args []string, preview func(Receipt) error) (receiveOptions, error) {
	const usage = "usage: lanmend plan-from OLD NEW | resume-from OLD NEW MAX_MiB < invitation"
	plan := args[0] == "plan-from"
	if (plan && len(args) != 3) || (!plan && len(args) != 4) || args[1] == "" || args[2] == "" {
		return receiveOptions{}, errors.New(usage)
	}
	var capBytes int64
	if !plan {
		amount, err := strconv.ParseUint(args[3], 10, 32)
		if err != nil || amount > 1<<18 {
			return receiveOptions{}, errors.New("payload limit must be an integer from 0 to 262144 MiB")
		}
		capBytes = int64(amount) << 20
	}
	return receiveOptions{from: args[1], review: func(_ context.Context, q Receipt) error {
		if plan {
			if err := preview(q); err != nil {
				return err
			}
			return errPlanOnly
		}
		if q.Received > capBytes {
			return errors.New("payload limit exceeded: need " + strconv.FormatInt(q.Received, 10) + " bytes; no blocks requested")
		}
		return nil
	}}, nil
}
