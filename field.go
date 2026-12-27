package main

import (
	"bufio"
	"context"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"time"
)

const fieldSize = 256 << 20
const fieldSchema = "lanmend-field/1"

var errField = errors.New("field trial incomplete; use a fresh invitation, unused reports and writable scratch space")

type fieldPhaseKey struct{}

// No invitation, address, machine ID or local path in these records.
type fieldMeta struct {
	Schema, Role, Run, OS, Arch, Version, Route, Sum string
}
type fieldSender struct {
	fieldMeta
	Phases map[string]fieldSent
}
type fieldReceived struct {
	Received, Reused, ElapsedMS int64
	Verified                    bool
}
type fieldReceiver struct {
	fieldMeta
	Phases     map[string]fieldReceived
	Checkpoint int64
	Copies     []int64
	MapBytes   int64
}

func fieldIdentity(role, code string) (fieldMeta, error) {
	parts := strings.Split(strings.TrimSpace(code), "#")
	if len(parts) != 3 || len(parts[1]) != 64 || len(parts[2]) < 20 {
		return fieldMeta{}, errField
	}
	if _, err := hex.DecodeString(parts[1]); err != nil {
		return fieldMeta{}, errField
	}
	host, _, err := net.SplitHostPort(parts[0])
	ip := net.ParseIP(host)
	if err != nil || ip.To4() == nil || (!ip.IsLoopback() && !ip.IsPrivate()) {
		return fieldMeta{}, errField
	}
	route := "private-ip"
	if ip.IsLoopback() {
		route = "loopback"
	}
	return fieldMeta{Schema: fieldSchema, Role: role, Run: digest([]byte(fieldSchema + "\n" + parts[1])),
		OS: runtime.GOOS, Arch: runtime.GOARCH, Version: strings.TrimSpace(versionText), Route: route, Sum: trialDigest}, nil
}

// Reproduce make_sample.py in 1 MiB increments inside a disposable trial directory.
func fieldFixture(ctx context.Context, path string, first, end int) error {
	f, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
	if err != nil {
		return err
	}
	defer f.Close()
	buf := make([]byte, 1<<20)
	for i := 256; i < len(buf); i++ {
		buf[i] = byte(i)
	}
	for i := first; i < end; i++ {
		if err := ctx.Err(); err != nil {
			return err
		}
		buf[0] = byte(i)
		if _, err = f.Write(buf); err != nil {
			return err
		}
	}
	return f.Sync()
}

func fieldSend(ctx context.Context, ip string, input io.Reader, output io.Writer) (report fieldSender, err error) {
	addr := net.ParseIP(ip)
	if addr.To4() == nil || (!addr.IsLoopback() && !addr.IsPrivate()) || addr.String() != ip {
		return report, errField
	}
	dir, err := os.MkdirTemp("", "lanmend-sender-")
	if err != nil {
		return report, err
	}
	defer func() { err = errors.Join(err, os.RemoveAll(dir)) }()
	path := filepath.Join(dir, "sample")
	if err = fieldFixture(ctx, path, 0, 256); err != nil {
		return report, err
	}
	life, stop := context.WithCancel(ctx)
	defer stop()
	ready := make(chan string, 1)
	finished := make(chan error, 1)
	var meter fieldMeter
	go func() {
		finished <- offerWithMeter(life, path, net.JoinHostPort(ip, "0"), func(s string) { ready <- s }, &meter)
	}()
	var code string
	select {
	case code = <-ready:
	case <-finished:
		return report, errField
	}
	report.fieldMeta, err = fieldIdentity("sender", code)
	if err == nil {
		_, err = fmt.Fprintln(output, code)
	}
	if err != nil {
		stop()
		<-finished
		return report, err
	}
	// Finish only after the other endpoint has the final report.
	done := make(chan error, 1)
	go func() { _, e := bufio.NewReader(io.LimitReader(input, 256)).ReadString('\n'); done <- e }()
	select {
	case err = <-done:
		stop()
		e := <-finished
		if err != nil || !errors.Is(e, http.ErrServerClosed) || ctx.Err() != nil {
			return report, errField
		}
	case <-finished:
		return report, errField
	}
	report.Phases = meter.snapshot()
	for _, name := range []string{"baseline", "cut", "resume", "salvage"} {
		if report.Phases[name].Manifests == 0 {
			return report, errField
		}
	}
	if report.Phases["cut"].Cuts == 0 {
		return report, errField
	}
	return report, nil
}

func fieldDigest(ctx context.Context, path string) (string, error) {
	f, err := regular(path)
	if err != nil {
		return "", err
	}
	defer f.Close()
	m, err := scanContext(ctx, f)
	return m.Sum, err
}

func fieldRead(ctx context.Context, code, parent, second string) (report fieldReceiver, err error) {
	report.fieldMeta, err = fieldIdentity("receiver", code)
	if err != nil {
		return report, err
	}
	first, err := os.MkdirTemp(parent, "lanmend-old-")
	if err != nil {
		return report, err
	}
	defer func() { err = errors.Join(err, os.RemoveAll(first)) }()
	last, err := os.MkdirTemp(second, "lanmend-new-")
	if err != nil {
		return report, err
	}
	defer func() { err = errors.Join(err, os.RemoveAll(last)) }()
	ctx = context.WithValue(ctx, configKey{}, first)
	report.Phases = make(map[string]fieldReceived)
	interrupted := filepath.Join(first, "incomplete")
	run := func(phase, target string, opts receiveOptions) error {
		attempt := context.WithValue(ctx, fieldPhaseKey{}, phase)
		started := time.Now()
		receipt, e := receiveWith(attempt, code, target, func(int64, int64) {}, opts)
		ms := time.Since(started).Milliseconds()
		if receipt.Sum != trialDigest {
			return errField
		}
		if phase == "cut" {
			if !errors.Is(e, io.ErrUnexpectedEOF) || receipt.Reused != 0 || receipt.Received <= 0 ||
				receipt.Received > fieldSize/2 || receipt.Received%block != 0 {
				return errField
			}
			if _, e = os.Lstat(target); !os.IsNotExist(e) {
				return errField
			}
			report.Checkpoint = receipt.Received
		} else {
			if e != nil || receipt.Received+receipt.Reused != fieldSize {
				return errField
			}
			sum, e := fieldDigest(ctx, target)
			if e != nil || sum != trialDigest {
				return errField
			}
			if e = os.Remove(target); e != nil {
				return e
			}
		}
		report.Phases[phase] = fieldReceived{receipt.Received, receipt.Reused, ms, phase != "cut"}
		return nil
	}
	if err = run("baseline", filepath.Join(last, "baseline"), receiveOptions{}); err != nil {
		return report, err
	}
	if err = run("cut", interrupted, receiveOptions{}); err != nil {
		return report, err
	}
	var planned Receipt
	opts := receiveOptions{from: interrupted, review: func(_ context.Context, q Receipt) error {
		if q.Sum != trialDigest || q.Received+q.Reused != fieldSize || q.Reused < report.Checkpoint {
			return errField
		}
		planned = q
		return nil
	}}
	if err = run("resume", filepath.Join(last, "resume"), opts); err != nil {
		return report, err
	}
	normal := report.Phases["resume"]
	if normal.Reused != report.Checkpoint || normal.Received != planned.Received {
		return report, errField
	}
	copies := []string{filepath.Join(first, "a"), filepath.Join(last, "b")}
	if err = fieldFixture(ctx, copies[0], 120, 192); err != nil {
		return report, err
	}
	if err = fieldFixture(ctx, copies[1], 188, 240); err != nil {
		return report, err
	}
	opts.seeds = &seedSelection{paths: copies}
	if err = run("salvage", filepath.Join(last, "salvage"), opts); err != nil {
		return report, err
	}
	q := opts.seeds.quote
	saved := report.Phases["salvage"]
	if q.Checkpoint != report.Checkpoint || len(q.Copies) != 2 || planned != q.Receipt ||
		saved.Received != q.Received || saved.Reused != q.Reused ||
		saved.Reused != q.Checkpoint+q.Copies[0]+q.Copies[1] {
		return report, errField
	}
	report.Copies, report.MapBytes = q.Copies, q.MapBytes
	return report, nil
}

func fieldCommand(parent context.Context, args []string, in io.Reader, out io.Writer) error {
	ctx, cancel := context.WithTimeout(parent, 30*time.Minute)
	defer cancel()
	if len(args) < 2 {
		return errField
	}
	var record any
	var err error
	var path string
	switch args[0] {
	case "field-send":
		if len(args) != 3 {
			return errField
		}
		path = args[2]
	case "field-receive":
		if len(args) != 2 && len(args) != 4 {
			return errField
		}
		path = args[1]
	default:
		return errField
	}
	if _, e := os.Lstat(path); path == "" || !os.IsNotExist(e) {
		return errField
	}
	if args[0] == "field-send" {
		record, err = fieldSend(ctx, args[1], in, out)
	} else {
		line, e := bufio.NewReader(io.LimitReader(in, 1024)).ReadString('\n')
		if e != nil {
			return errField
		}
		var old, newDir string
		if len(args) == 4 {
			old, newDir = args[2], args[3]
		}
		record, err = fieldRead(ctx, strings.TrimSpace(line), old, newDir)
	}
	if err != nil {
		return errField
	}
	data, err := json.MarshalIndent(record, "", "  ")
	if err != nil {
		return errField
	}
	f, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	if err != nil {
		return errField
	}
	err = persist(f, append(data, '\n'))
	if e := f.Close(); e != nil || err != nil {
		return errField
	}
	return nil
}
