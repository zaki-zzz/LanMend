package main

import (
	"context"
	"database/sql"
	"io"
	"os"
	"path/filepath"
)

type receiveOptions struct {
	compact  bool
	seeds    *seedSelection
	trial    bool
	previous bool
	from     string
	review   func(context.Context, Receipt) error
}

// A previous checkpoint stays read-only. The sender never selects a path or
// a cache directory. Keep the search bounded even after many completed jobs.
type previousVersions []*os.Root

func (v previousVersions) close() {
	for _, dir := range v {
		dir.Close()
	}
}

func findPrevious(ctx context.Context, db *sql.DB, path, current string) (previousVersions, error) {
	rows, err := db.QueryContext(ctx, "SELECT nonce FROM staging WHERE path=? AND hash<>? ORDER BY rowid DESC LIMIT 32", path, current)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var dirs previousVersions
	for len(dirs) < 3 && rows.Next() {
		var nonce string
		if err := rows.Scan(&nonce); err != nil {
			dirs.close()
			return nil, err
		}
		if !filepath.IsLocal(nonce) || filepath.Base(nonce) != nonce || nonce == "." {
			continue
		}
		name := filepath.Join(filepath.Dir(path), ".relay-"+nonce)
		st, err := os.Lstat(name)
		if err != nil || !st.IsDir() {
			continue
		}
		dir, err := os.OpenRoot(name)
		if err != nil {
			continue
		}
		now, err := dir.Stat(".")
		if err != nil || !os.SameFile(st, now) {
			dir.Close()
			continue
		}
		dirs = append(dirs, dir)
	}
	if err := rows.Err(); err != nil {
		dirs.close()
		return nil, err
	}
	return dirs, nil
}

func openSavedBlock(dir *os.Root, name string, n int64) *os.File {
	st, err := dir.Lstat(name)
	if err != nil || !st.Mode().IsRegular() || st.Size() != n {
		return nil
	}
	f, err := dir.Open(name)
	if err != nil {
		return nil
	}
	actual, err := f.Stat()
	if err != nil || !os.SameFile(st, actual) || actual.Size() != n || !oneLink(f) {
		f.Close()
		return nil
	}
	return f
}

func oldBlock(dir *os.Root, name string, n int64, sum string) []byte {
	f := openSavedBlock(dir, name, n)
	if f == nil {
		return nil
	}
	defer f.Close()
	b, err := io.ReadAll(io.LimitReader(f, n+1))
	if err != nil || int64(len(b)) != n || digest(b) != sum {
		return nil
	}
	return b
}
