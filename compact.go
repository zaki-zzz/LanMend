package main

import (
	"context"
	"crypto/rand"
	"database/sql"
	"errors"
	"io"
	"os"
	"path/filepath"
	"strconv"
	"sync"
)

const compactSchema = `
CREATE TABLE IF NOT EXISTS compact (
    path TEXT PRIMARY KEY, hash TEXT NOT NULL, nonce TEXT UNIQUE NOT NULL, identity TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS compact_blocks (
    nonce TEXT NOT NULL, idx INTEGER NOT NULL, PRIMARY KEY(nonce,idx)
);`

var (
	errUseCompact     = errors.New("use receive-compact to resume this destination")
	errUseRegular     = errors.New("resume the ordinary checkpoint or choose another destination")
	errCompactVersion = errors.New("resume with the original source or choose another destination")
	errCompactChanged = errors.New("compact file is missing, shared or changed")
)

type compactFile struct {
	assemblyFile
	nonce string
	saved []bool // immutable snapshot taken before workers start
}

func (f *compactFile) owned() bool {
	return f.unchanged() && oneLink(f.File)
}

// The caller holds the destination lock. Never discover temporary files by
// globbing or recreate a missing registered file.
func openCompact(ctx context.Context, db *sql.DB, path string, m Manifest) (*compactFile, error) {
	root, err := registeredRoot(ctx, db, path, m.Sum)
	if err != nil {
		return nil, err
	}
	if root != nil {
		root.Close()
		return nil, errUseRegular
	}
	var sum, nonce, id string
	err = db.QueryRowContext(ctx, "SELECT hash,nonce,identity FROM compact WHERE path=?", path).Scan(&sum, &nonce, &id)
	fresh := errors.Is(err, sql.ErrNoRows)
	if !fresh && err != nil {
		return nil, err
	}
	if fresh {
		nonce = rand.Text()
	} else if sum != m.Sum {
		return nil, errCompactVersion
	}
	if !validCompactNonce(nonce) {
		return nil, errCompactChanged
	}
	name := filepath.Join(filepath.Dir(path), ".lanmend-"+nonce)
	flags := os.O_RDWR
	var before os.FileInfo
	if fresh {
		flags |= os.O_CREATE | os.O_EXCL
	} else {
		before, err = os.Lstat(name)
		if err != nil || !before.Mode().IsRegular() || before.Size() != m.Size {
			return nil, errCompactChanged
		}
	}
	handle, err := os.OpenFile(name, flags, 0600)
	if err != nil {
		return nil, err
	}
	st, err := handle.Stat()
	if err != nil {
		handle.Close()
		return nil, err
	}
	f := &compactFile{assemblyFile{handle, st}, nonce, make([]bool, len(m.Blocks))}
	keep := false
	defer func() {
		if !keep {
			handle.Close()
			if fresh && f.unchanged() {
				os.Remove(name)
			}
		}
	}()
	actual := assemblyID(handle)
	if actual == "" || !f.owned() {
		return nil, errCompactChanged
	}
	if fresh {
		// Volumes without sparse storage can still use one full allocation.
		requestSparse(handle)
		if err = handle.Truncate(m.Size); err != nil {
			return nil, err
		}
		if err = handle.Sync(); err != nil {
			return nil, err
		}
		if _, err = db.ExecContext(ctx, "INSERT INTO compact(path,hash,nonce,identity) VALUES(?,?,?,?)", path, m.Sum, nonce, actual); err != nil {
			return nil, err
		}
	} else {
		if id != actual || !os.SameFile(before, st) {
			return nil, errCompactChanged
		}
		rows, err := db.QueryContext(ctx, "SELECT idx FROM compact_blocks WHERE nonce=?", nonce)
		if err != nil {
			return nil, err
		}
		defer rows.Close()
		for rows.Next() {
			var i int
			if err = rows.Scan(&i); err != nil {
				return nil, err
			}
			if i < 0 || i >= len(f.saved) {
				return nil, errCompactChanged
			}
			f.saved[i] = true
		}
		if err = rows.Err(); err != nil {
			return nil, err
		}
	}
	keep = true
	return f, nil
}

func validCompactNonce(s string) bool {
	// crypto/rand.Text uses base32 and may grow in future Go versions.
	if len(s) < 26 || len(s) > 128 {
		return false
	}
	for _, c := range s {
		if !(c >= 'A' && c <= 'Z' || c >= '2' && c <= '7') {
			return false
		}
	}
	return true
}

func (f *compactFile) fetch(ctx context.Context, m Manifest, i int, get readPeer) (bool, error) {
	k := pieceAt(m, i)
	offset := int64(i) * block
	if f.saved[i] {
		data := make([]byte, k.size)
		if _, err := f.ReadAt(data, offset); err != nil {
			return false, err
		}
		if digest(data) == k.sum {
			return true, nil
		}
	}
	data, err := get("/block/"+strconv.Itoa(i), k.size)
	if err != nil {
		return false, err
	}
	if int64(len(data)) != k.size || digest(data) != k.sum {
		return false, errors.New("block mismatch")
	}
	if err = ctx.Err(); err != nil {
		return false, err
	}
	if !f.owned() {
		return false, errCompactChanged
	}
	n, err := f.WriteAt(data, offset)
	if err != nil {
		return false, err
	}
	if n != len(data) {
		return false, io.ErrShortWrite
	}
	return false, f.Sync()
}

// Publish by linking the verified inode, without replacing an existing file.
func (f *compactFile) publish(ctx context.Context, db *sql.DB, path string, m Manifest) error {
	if !f.owned() {
		return errCompactChanged
	}
	if _, err := f.Seek(0, io.SeekStart); err != nil {
		return err
	}
	verified, err := scanContext(ctx, f.File)
	if err != nil {
		return err
	}
	if verified.Size != m.Size || verified.Sum != m.Sum {
		return errors.New("verification failed")
	}
	if !f.owned() {
		return errCompactChanged
	}
	if err = f.Close(); err != nil {
		return err
	}
	if err = ctx.Err(); err != nil {
		return err
	}
	if !f.unchanged() {
		return errCompactChanged
	}
	if err = os.Link(f.Name(), path); err != nil {
		return err
	}
	if !f.unchanged() {
		return errCompactChanged
	}
	if err = os.Remove(f.Name()); err != nil {
		return err
	}
	tx, err := db.Begin()
	if err != nil {
		return err
	}
	defer tx.Rollback()
	if _, err = tx.Exec("DELETE FROM compact_blocks WHERE nonce=?", f.nonce); err != nil {
		return err
	}
	if _, err = tx.Exec("DELETE FROM compact WHERE path=? AND nonce=?", path, f.nonce); err != nil {
		return err
	}
	return tx.Commit()
}

func receiveCompact(ctx context.Context, cancel context.CancelFunc, db *sql.DB, path string, m Manifest, get readPeer, progress func(int64, int64)) (Receipt, error) {
	out := Receipt{Sum: m.Sum}
	file, err := openCompact(ctx, db, path, m)
	if err != nil {
		return out, err
	}
	defer file.Close()
	var mu sync.Mutex
	err = runBlockWorkers(ctx, cancel, len(m.Blocks), func(i int) error {
		reused, err := file.fetch(ctx, m, i, get)
		if err != nil {
			return err
		}
		mu.Lock()
		defer mu.Unlock()
		n := pieceAt(m, i).size
		if reused {
			out.Reused += n
		} else {
			// A zero-filled hole cannot count as a resumed block.
			if _, err = db.Exec("INSERT OR IGNORE INTO compact_blocks(nonce,idx) VALUES(?,?)", file.nonce, i); err != nil {
				return err
			}
			out.Received += n
		}
		progress(out.Reused+out.Received, m.Size)
		return nil
	})
	if err != nil {
		return out, err
	}
	return out, file.publish(ctx, db, path, m)
}
