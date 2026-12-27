package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"runtime"
	"time"
)

type diagnosis struct {
	Schema                           int
	OS, Arch                         string
	CanSync, CanLink, IsolatedSQLite bool
	Workers, BlockBytes              int
}

func doctor(dir string) (diagnosis, error) {
	report := diagnosis{Schema: 1, OS: runtime.GOOS, Arch: runtime.GOARCH, Workers: workers, BlockBytes: block}
	tmp, e := os.MkdirTemp(dir, "relay-check-")
	if e != nil {
		return report, e
	}
	defer os.RemoveAll(tmp)
	path := filepath.Join(tmp, "write")
	f, e := privateFile(path)
	if e != nil {
		return report, e
	}
	e = persist(f, []byte("test"))
	f.Close()
	if e != nil {
		return report, e
	}
	report.CanSync = true
	if e = os.Link(path, filepath.Join(tmp, "link")); e != nil {
		return report, e
	}
	report.CanLink = true
	db, e := ledgerAt(tmp)
	if e != nil {
		return report, e
	}
	defer db.Close()
	report.IsolatedSQLite = true
	return report, nil
}

type sampleReport struct {
	Schema                 int
	OS, Arch, Transport    string
	Size, Reused, Received int64
	RecoveryMS             int64
	Verified               bool
}

// This command runs only on loopback using a generated, disposable file.
// No path, IP, filename, hash, machine identity or invitation is included.
func benchmark(parent context.Context, dir string) (sampleReport, error) {
	return runSample(parent, dir, func(samplePhase) {})
}

type samplePhase int

const (
	sampleWriting samplePhase = iota
	sampleSending
	sampleResuming
	sampleVerifying
)

var errSampleCleanup = errors.New("could not remove temporary sample")

func runSample(parent context.Context, dir string, phase func(samplePhase)) (result sampleReport, err error) {
	result = sampleReport{Schema: 1, OS: runtime.GOOS, Arch: runtime.GOARCH, Transport: "loopback", Size: 64 << 20}
	if err := parent.Err(); err != nil {
		return result, err
	}
	phase(sampleWriting)
	root, e := os.MkdirTemp(dir, "relay-bench-")
	if e != nil {
		return result, e
	}
	defer func() {
		if e := os.RemoveAll(root); e != nil {
			result.Verified = false
			err = errSampleCleanup
		}
	}()
	ctx, cancel := context.WithTimeout(parent, 2*time.Minute)
	defer cancel()
	src := filepath.Join(root, "source")
	dst := filepath.Join(root, "target")
	ctx = context.WithValue(ctx, configKey{}, root)
	f, e := os.OpenFile(src, os.O_EXCL|os.O_CREATE|os.O_WRONLY, 0600)
	if e != nil {
		return result, e
	}
	buf := make([]byte, block)
	for i := 0; i < int(result.Size)/block; i++ {
		if e := ctx.Err(); e != nil {
			f.Close()
			return result, e
		}
		buf[0] = byte(i + 1)
		if _, e = f.Write(buf); e != nil {
			f.Close()
			return result, e
		}
	}
	if e = f.Close(); e != nil {
		return result, e
	}
	interrupted := false
	run := func(interrupt bool) (Receipt, error) {
		trial, stop := context.WithCancel(ctx)
		defer stop()
		ready := make(chan string, 1)
		finished := make(chan error, 1)
		go func() { finished <- offer(trial, src, "127.0.0.1:0", func(code string) { ready <- code }) }()
		var code string
		select {
		case code = <-ready:
		case err := <-finished:
			return Receipt{}, err
		case <-trial.Done():
			<-finished
			return Receipt{}, trial.Err()
		}
		r, err := receive(trial, code, dst, func(d, n int64) {
			if interrupt && d >= n/2 {
				interrupted = true
				stop()
			}
		})
		stop()
		<-finished
		return r, err
	}
	phase(sampleSending)
	_, e = run(true)
	if ctx.Err() != nil {
		return result, ctx.Err()
	}
	if !interrupted || e == nil {
		return result, errors.New("interruption failed")
	}
	if _, e = os.Lstat(dst); !os.IsNotExist(e) {
		return result, errors.New("partial incorrectly published")
	}
	phase(sampleResuming)
	start := time.Now()
	r, e := run(false)
	if e != nil {
		return result, e
	}
	result.RecoveryMS = time.Since(start).Milliseconds()
	result.Reused, result.Received = r.Reused, r.Received
	phase(sampleVerifying)
	out, e := regular(dst)
	if e != nil {
		return result, e
	}
	defer out.Close()
	m, e := scanContext(ctx, out)
	if e != nil {
		return result, e
	}
	result.Verified = m.Sum == r.Sum && m.Size == result.Size && r.Reused > 0 && r.Received > 0 && r.Received+r.Reused == result.Size
	if !result.Verified {
		return result, errors.New("receipt mismatch")
	}
	return result, nil
}

func diagnostics(ctx context.Context, args []string, w io.Writer) error {
	if len(args) < 2 || args[1] != "--json" || len(args) > 3 {
		return fmt.Errorf("usage: lanmend %s --json [WORKDIR]", args[0])
	}
	dir := ""
	if len(args) == 3 {
		dir = args[2]
	}
	var output any
	var err error
	if args[0] == "doctor" {
		output, err = doctor(dir)
	} else {
		output, err = benchmark(ctx, dir)
	}
	if e := json.NewEncoder(w).Encode(output); e != nil {
		return e
	}
	// OS errors may contain paths, so only report a stable diagnostic.
	if err != nil {
		return errors.New("diagnostic incomplete: check permissions, storage and loopback support")
	}
	return nil
}
