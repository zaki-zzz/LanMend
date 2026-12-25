package main

import (
	"database/sql"
	"errors"
	"os"
	"path/filepath"
	"strconv"
	"strings"
)

// The caller owns the destination lock. Each source version has a different
// locally generated staging nonce. Never scan for files by prefix: old builds
// left no ownership record and an unrelated file could have the same name.
func reclaimAssembly(dir, name, id string) error {
	digits, ok := strings.CutPrefix(name, "assemble-")
	if !ok || id == "" {
		return nil
	}
	if _, err := strconv.ParseUint(digits, 10, 32); err != nil {
		return nil
	}
	root, err := os.OpenRoot(dir)
	if err != nil {
		return err
	}
	defer root.Close()
	before, err := root.Lstat(name)
	if os.IsNotExist(err) {
		return nil
	}
	if err != nil {
		return err
	}
	if !before.Mode().IsRegular() {
		return nil
	}
	file, err := root.Open(name)
	if err != nil {
		return err
	}
	current, err := file.Stat()
	owned := err == nil && os.SameFile(before, current) && oneLink(file) && assemblyID(file) == id
	file.Close()
	if err != nil || !owned {
		return err
	}
	after, err := root.Lstat(name)
	if err != nil || !os.SameFile(current, after) {
		return err
	}
	return root.Remove(name)
}

type assemblyFile struct {
	*os.File
	original os.FileInfo
}

func (f *assemblyFile) unchanged() bool {
	st, err := os.Lstat(f.Name())
	return err == nil && st.Mode().IsRegular() && os.SameFile(f.original, st)
}

func startAssembly(db *sql.DB, dir, nonce string) (*assemblyFile, error) {
	if _, err := db.Exec("CREATE TABLE IF NOT EXISTS assembly (nonce TEXT PRIMARY KEY, name TEXT NOT NULL, identity TEXT NOT NULL)"); err != nil {
		return nil, err
	}
	var name, id string
	err := db.QueryRow("SELECT name,identity FROM assembly WHERE nonce=?", nonce).Scan(&name, &id)
	if err == nil {
		if err = reclaimAssembly(dir, name, id); err != nil {
			return nil, err
		}
	} else if !errors.Is(err, sql.ErrNoRows) {
		return nil, err
	}
	tmp, err := os.CreateTemp(dir, "assemble-")
	if err != nil {
		return nil, err
	}
	original, err := tmp.Stat()
	if err != nil {
		tmp.Close()
		return nil, err
	}
	scratch := &assemblyFile{tmp, original}
	// Record the identity of the open file before writing any payload.
	_, err = db.Exec("INSERT OR REPLACE INTO assembly VALUES(?,?,?)", nonce, filepath.Base(tmp.Name()), assemblyID(tmp))
	if err != nil {
		tmp.Close()
		if scratch.unchanged() {
			os.Remove(tmp.Name())
		}
		return nil, err
	}
	return scratch, nil
}

// Keep the record if removal failed so a later retry can attempt it again.
func finishAssembly(db *sql.DB, tmp *assemblyFile, nonce string) {
	tmp.Close()
	if !tmp.unchanged() {
		return
	}
	if err := os.Remove(tmp.Name()); err == nil || os.IsNotExist(err) {
		db.Exec("DELETE FROM assembly WHERE nonce=? AND name=?", nonce, filepath.Base(tmp.Name()))
	}
}
