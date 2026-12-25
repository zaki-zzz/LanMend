//go:build darwin || linux

package main

import (
	"os"
	"syscall"
)

func oneLink(f *os.File) bool {
	st, err := f.Stat()
	if err != nil {
		return false
	}
	raw, ok := st.Sys().(*syscall.Stat_t)
	return ok && raw.Nlink == 1
}

func takeLock(f *os.File) error {
	return syscall.Flock(int(f.Fd()), syscall.LOCK_EX|syscall.LOCK_NB)
}
