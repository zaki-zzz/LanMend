package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestFieldIdentityPrivacy(t *testing.T) {
	fp, secret := strings.Repeat("a", 64), strings.Repeat("b", 24)
	code := "10.0.0.1:1234#" + fp + "#" + secret
	a, err := fieldIdentity("sender", code)
	if err != nil {
		t.Fatal(err)
	}
	b, err := fieldIdentity("receiver", code)
	if err != nil || b.Run != a.Run || b.Route != "private-ip" || len(b.Run) != 64 {
		t.Fatal("identity")
	}
	other, err := fieldIdentity("receiver", strings.Replace(code, fp, strings.Repeat("c", 64), 1))
	if err != nil || other.Run == b.Run {
		t.Fatal("reused identity")
	}
	data, err := json.Marshal(b)
	if err != nil {
		t.Fatal(err)
	}
	for _, v := range []string{fp, secret, "10.0.0.1", "1234#"} {
		if bytes.Contains(data, []byte(v)) {
			t.Fatal("private invitation in report")
		}
	}
	for _, bad := range []string{"", "bad", strings.Replace(code, fp, strings.Repeat("x", 64), 1), strings.Replace(code, "10.0.0.1", "192.0.2.1", 1)} {
		if _, err := fieldIdentity("receiver", bad); err == nil {
			t.Fatal("invalid identity")
		}
	}
}

func TestFieldRefusesInvalidRuns(t *testing.T) {
	path := filepath.Join(t.TempDir(), "report.json")
	var out bytes.Buffer
	attempt := func(args ...string) {
		t.Helper()
		err := fieldCommand(context.Background(), args, strings.NewReader("invalid invitation\n"), &out)
		if !errors.Is(err, errField) || out.Len() != 0 {
			t.Fatal("unexpected output")
		}
	}
	for _, ip := range []string{"", "0.0.0.0", "::1", "example.com", "203.0.113.1", "::ffff:127.0.0.1"} {
		attempt("field-send", ip, path)
	}
	attempt("field-receive", path)
	attempt("field-receive", path, "unexpected")
	if _, err := os.Stat(path); !os.IsNotExist(err) {
		t.Fatal("published failed run")
	}
	if err := os.WriteFile(path, []byte("original"), 0600); err != nil {
		t.Fatal(err)
	}
	attempt("field-send", "127.0.0.1", path)
	attempt("field-receive", path)
	if data, err := os.ReadFile(path); err != nil || string(data) != "original" {
		t.Fatal("clobbered report")
	}
}

func TestFieldRange(t *testing.T) {
	ctx := context.Background()
	path := filepath.Join(t.TempDir(), "seed")
	if err := fieldFixture(ctx, path, 120, 121); err != nil {
		t.Fatal(err)
	}
	if sum, err := fieldDigest(ctx, path); err != nil || sum != "36c9811d5e2432d47df29e8710f39821f7d0e3f5b0b86f1363f14fb0fba55dfd" {
		t.Fatal("range mismatch")
	}
	if err := fieldFixture(ctx, path, 188, 240); !os.IsExist(err) {
		t.Fatal("replaced seed")
	}
	if err := offerWithMeter(ctx, path, "127.0.0.1:0", func(string) { t.Fatal("offered personal data") }, &fieldMeter{}); !errors.Is(err, errTrialSource) {
		t.Fatal(err)
	}
}
