//go:build !cli

package main

import (
	"context"
	"errors"
	"os"
	"reflect"
	"strings"
	"testing"
)

func TestSampleLifecycle(t *testing.T) {
	for _, stopAt := range []samplePhase{-1, sampleWriting, sampleSending, sampleResuming, sampleVerifying} {
		parent := t.TempDir()
		ctx, cancel := context.WithCancel(context.Background())
		var stages []samplePhase
		report, err := runSample(ctx, parent, func(p samplePhase) {
			stages = append(stages, p)
			if p == stopAt {
				cancel()
			}
		})
		cancel()
		if stopAt < 0 {
			if err != nil || !report.Verified || report.Transport != "loopback" ||
				report.Reused < 32<<20 || report.Received <= 0 || report.Received+report.Reused != 64<<20 {
				t.Fatalf("receipt %+v err %v", report, err)
			}
			if !reflect.DeepEqual(stages, []samplePhase{sampleWriting, sampleSending, sampleResuming, sampleVerifying}) {
				t.Fatalf("phases %v", stages)
			}
		} else if !errors.Is(err, context.Canceled) || report.Verified || stages[len(stages)-1] != stopAt {
			t.Fatalf("cancel at %d: %v %+v %v", stopAt, stages, report, err)
		}
		if files, e := os.ReadDir(parent); e != nil || len(files) != 0 {
			t.Fatalf("cleanup %v, %v", files, e)
		}
	}
}

func TestSampleMessages(t *testing.T) {
	good := sampleReport{Verified: true, Size: 64 << 20, Reused: 36 << 20, Received: 28 << 20}
	bad := good
	bad.Received = 0
	for _, zh := range []bool{false, true} {
		u := ui{zh: zh}
		text := u.sampleResult(good, nil)
		for _, want := range []string{"36 MiB", "28 MiB", "SHA-256", u.tr("Verified", "已校验")} {
			if !strings.Contains(text, want) {
				t.Fatal(text)
			}
		}
		for _, err := range []error{nil, errors.New("SECRET"), context.Canceled, errSampleCleanup} {
			msg := u.sampleResult(bad, err)
			if strings.Contains(msg, "SECRET") || strings.Contains(msg, "SHA-256") {
				t.Fatal(msg)
			}
			if err == errSampleCleanup && !strings.Contains(msg, u.tr("remain", "残留")) {
				t.Fatal(msg)
			}
		}
	}
}
