//go:build darwin || linux

package main

import (
	"fmt"
	"os"
	"syscall"
)

func assemblyID(f *os.File) string {
	st, err := f.Stat()
	if err != nil {
		return ""
	}
	raw, ok := st.Sys().(*syscall.Stat_t)
	if !ok || raw.Ino == 0 {
		return ""
	}
	return fmt.Sprintf("unix:%x:%x", raw.Dev, raw.Ino)
}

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

// Extending a new file leaves holes on filesystems that support them.
func requestSparse(f *os.File) {}
