package main

import (
	"errors"
	"fmt"

	"os"
	"path/filepath"
)

// Never open a link or truncate an existing file. Exclusive create protects
// against a new path appearing between Lstat and OpenFile.
func privateFile(path string) (*os.File, error) {
	before, err := os.Lstat(path)
	flags := os.O_RDWR
	if os.IsNotExist(err) {
		flags |= os.O_CREATE | os.O_EXCL
	} else if err != nil {
		return nil, err
	} else if !before.Mode().IsRegular() {
		return nil, errors.New("unsafe cache entry")
	}
	f, err := os.OpenFile(path, flags, 0600)
	if err != nil {
		return nil, err
	}
	after, err := f.Stat()
	if err != nil || !after.Mode().IsRegular() || (before != nil && !os.SameFile(before, after)) || !oneLink(f) {
		f.Close()
		return nil, errors.New("cache entry is shared or changed")
	}
	return f, nil
}

// A process crash drops the OS lock. Persistent zero-length lock files avoid
// races between unlink and a second open on Unix.
func lockJob(path string) (*os.File, error) {
	base, err := os.UserConfigDir()
	if err != nil {
		return nil, err
	}
	dir := filepath.Join(base, "RelayLab", "locks")
	if err = os.MkdirAll(dir, 0700); err != nil {
		return nil, err
	}
	f, err := privateFile(filepath.Join(dir, digest([]byte(path))))
	if err != nil {
		return nil, err
	}
	if err = takeLock(f); err != nil {
		f.Close()
		return nil, fmt.Errorf("destination busy: %w", err)
	}
	return f, nil
}
