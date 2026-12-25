//go:build !cli

package main

import (
	"context"
	"errors"
	"net"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

func TestLayoutConnectionGuidance(t *testing.T) {
	wrap := func(err error) error {
		return &url.Error{Op: "Get", URL: "https://192.168.1.2:9999/manifest", Err: err}
	}
	for _, tc := range []struct {
		err    error
		en, zh string
	}{
		{wrap(&net.OpError{Op: "dial", Err: context.DeadlineExceeded}), "Connection timed out", "连接超时"},
		{wrap(&net.OpError{Op: "read", Err: context.DeadlineExceeded}), "same save path", "原保存路径"},
		{wrap(errors.New("test network error")), "Connection failed", "连接失败"},
		{&net.OpError{Op: "listen", Err: os.ErrPermission}, "start sharing", "开启分享"},
		{os.ErrPermission, "folder", "目录"},
	} {
		for zh, want := range map[bool]string{true: tc.zh, false: tc.en} {
			got := (&ui{zh: zh}).problem(tc.err)
			if !strings.Contains(got, want) || strings.Contains(got, "192.168.") || strings.Contains(got, "manifest") {
				t.Errorf("expected %q, got %q", want, got)
			}
		}
	}
}

func TestLayoutMismatchedInvitation(t *testing.T) {
	dir := t.TempDir()
	src := filepath.Join(dir, "sample")
	if err := os.WriteFile(src, []byte("sample"), 0600); err != nil {
		t.Fatal(err)
	}
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	codes := make(chan string, 1)
	done := make(chan error, 1)
	go func() { done <- offer(ctx, src, "127.0.0.1:0", func(code string) { codes <- code }) }()
	var fields []string
	select {
	case code := <-codes:
		fields = strings.Split(code, "#")
	case err := <-done:
		t.Fatal(err)
	case <-ctx.Done():
		t.Fatal(ctx.Err())
	}
	fields[1] = strings.Repeat("0", 64)
	path := filepath.Join(dir, "out")
	_, err := receive(ctx, strings.Join(fields, "#"), path, func(int64, int64) {})
	cancel()
	if e := <-done; !errors.Is(e, http.ErrServerClosed) {
		t.Fatal(e)
	}
	if !errors.Is(err, errSenderCertificate) {
		t.Fatalf("unexpected error type %T", err)
	}
	for zh, want := range map[bool]string{false: "certificate", true: "证书"} {
		msg := (&ui{zh: zh}).problem(err)
		if !strings.Contains(msg, want) || strings.Contains(msg, fields[0]) || strings.Contains(msg, fields[2]) {
			t.Error("missing or unredacted certificate guidance")
		}
	}
	if _, e := os.Stat(path); !errors.Is(e, os.ErrNotExist) {
		t.Error("unexpected destination")
	}
}
