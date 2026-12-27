package main

import "syscall"

func cpu() (float64, error) {
	handle, err := syscall.GetCurrentProcess()
	if err != nil {
		return 0, err
	}
	var start, end, kernel, user syscall.Filetime
	err = syscall.GetProcessTimes(handle, &start, &end, &kernel, &user)
	ticks := func(t syscall.Filetime) uint64 { return uint64(t.HighDateTime)<<32 | uint64(t.LowDateTime) }
	return float64(ticks(kernel)+ticks(user)) / 1e7, err
}
