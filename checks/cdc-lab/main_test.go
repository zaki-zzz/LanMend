package main

import (
	"os"
	"path/filepath"
	"testing"
)

func TestReconstructionAndAccounting(t *testing.T) {
	cases := []struct {
		name  string
		fixed int64
	}{
		{"seeded_shift_insert_full", size + 1}, // CDC literals are bounded below by insertion byte; asserted separately.
		{"repetitive_half_last_edit", 8 << 20},
		{"seeded_half_last_edit", 8 << 20},
		{"seeded_unchanged_full", 0},
		{"seeded_corrupt_full", 4 << 20},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			dir := t.TempDir()
			src, basis, e := prepare(dir, tc.name)
			if e != nil {
				t.Fatal(e)
			}
			want, e := digest(src)
			if e != nil {
				t.Fatal(e)
			}
			for _, method := range []string{"fixed4MiB", "fastcdc"} {
				r, e := model(src, basis, filepath.Join(dir, method), method, want)
				if e != nil {
					t.Fatal(e)
				}
				if r.SHA != want {
					t.Fatal("SHA mismatch")
				}
				s, e := os.Stat(src)
				if e != nil {
					t.Fatal(e)
				}
				if r.Literal+r.Reused != s.Size() {
					t.Fatal("accounting mismatch")
				}
				if method == "fixed4MiB" && r.Literal != tc.fixed {
					t.Fatalf("fixed literal: got %d expected %d", r.Literal, tc.fixed)
				}
				if method == "fastcdc" {
					if tc.name == "seeded_shift_insert_full" && !(r.Literal > 0 && r.Literal < block) {
						t.Fatalf("shift should resynchronize: %d", r.Literal)
					}
					if tc.name == "seeded_unchanged_full" && r.Literal != 0 {
						t.Fatal("unchanged not reused")
					}
					if tc.name == "seeded_half_last_edit" && r.Literal <= tc.fixed {
						t.Fatal("seeded CDC counterexample disappeared")
					}
					if tc.name == "seeded_corrupt_full" && r.Literal == 0 {
						t.Fatal("corruption unrecognized")
					}
				}
			}
		})
	}
}

func TestRsyncUnavailable(t *testing.T) {
	t.Setenv("PATH", "")
	r, e := syncFile("absent", "absent", "absent", "absent")
	if e != nil || r.Error != "unavailable: rsync not installed" {
		t.Fatalf("expected unavailable, got %+v, %v", r, e)
	}
}

func TestClippedOffsets(t *testing.T) {
	spans := union([]span{{4, 9, 100}, {0, 6, 10}, {2, 4, 33}, {12, 14, 80}})
	if len(spans) != 3 || spans[1] != (span{6, 9, 102}) || spans[2] != (span{12, 14, 80}) {
		t.Fatal(spans)
	}
}
func TestUnionReconstruct(t *testing.T) {
	for _, name := range []string{"seeded_shift_insert_full", "seeded_half_last_edit", "repetitive_half_last_edit", "seeded_corrupt_full", "seeded_unchanged_full"} {
		src, basis, err := prepare(t.TempDir(), name)
		if err != nil {
			t.Fatal(err)
		}
		rec, err := compare(src, basis)
		if err != nil {
			t.Fatal(err)
		}
		hits := rec.Results[2]
		fourth := rec.Results[3]
		if fourth.Literal > hits.Literal || fourth.FineUnique < 1 || fourth.FineBlocks < fourth.FineUnique {
			t.Fatal("fine index", fourth)
		}
		if name == "seeded_corrupt_full" && fourth.Literal != 4096 {
			t.Fatal("repair granularity", fourth.Literal)
		}
		for _, r := range rec.Results {
			if (r.Method != "fineUnion" && hits.Literal > r.Literal) || r.SHA != rec.SourceSHA || r.Literal+r.Reused != rec.SourceBytes {
				t.Fatal(name, r)
			}
		}
	}
}
