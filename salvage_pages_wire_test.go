package main

import (
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"math/rand"
	"net/http"
	"net/http/httptest"
	"os"
	"strconv"
	"strings"
	"testing"
)

func pageWireFixture(t *testing.T, src []byte) (*http.ServeMux, *os.File) {
	t.Helper()
	f, err := os.CreateTemp(t.TempDir(), "source")
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { f.Close() })
	if _, err = f.WriteAt(src, 0); err != nil {
		t.Fatal(err)
	}
	m, err := scan(f)
	if err != nil {
		t.Fatal(err)
	}
	mux := http.NewServeMux()
	mountSalvagePages(mux, f, m)
	return mux, f
}

func checkPageWire(t *testing.T, mux *http.ServeMux, path string, status int, want []byte) {
	t.Helper()
	r := httptest.NewRequest("GET", "/salvage/v2/"+path, nil)
	w := httptest.NewRecorder()
	mux.ServeHTTP(w, r)
	if w.Code != status {
		t.Fatalf("%s: status %d, want %d", path, w.Code, status)
	}
	if status != http.StatusOK {
		if w.Header().Get("Content-Type") == "application/octet-stream" {
			t.Fatal("binary error response")
		}
		return
	}
	if w.Header().Get("Content-Type") != "application/octet-stream" ||
		w.Header().Get("Content-Length") != strconv.Itoa(len(want)) ||
		!bytes.Equal(w.Body.Bytes(), want) {
		t.Fatalf("%s: unexpected headers or body, got %d bytes, want %d", path, w.Body.Len(), len(want))
	}
}

func TestSalvagePagesWireOrder(t *testing.T) {
	// Nine pages, with one short tail. Across the byte boundary select
	// pages 0, 2, 7 and 8, so both byte and bit order are observable.
	src := make([]byte, 8*4096+31)
	for i := range src {
		src[i] = byte(i/4096 + 1)
	}
	mux, _ := pageWireFixture(t, src)
	var hashes, want []byte
	for i := 0; i < 9; i++ {
		page := src[i*4096 : min(len(src), (i+1)*4096)]
		hash := sha256.Sum256(page)
		hashes = append(hashes, hash[:]...)
		if i == 0 || i == 2 || i >= 7 {
			want = append(want, page...)
		}
	}
	checkPageWire(t, mux, "pages/0/0", 200, hashes)
	checkPageWire(t, mux, "data/0/0/8501", 200, want)
	checkPageWire(t, mux, "data/0/0/0001", 200, src[8*4096:])
	checkPageWire(t, mux, "data/0/0/ff01", 200, src)
	checkPageWire(t, mux, "data/0/0/FF01", 200, src)
}

func TestSalvagePagesWireChunkRelative(t *testing.T) {
	// Deliberately choose a non-page-aligned v1 cut in block 1.
	src := make([]byte, block+3*(1<<20)+7)
	rand.New(rand.NewSource(129)).Read(src[block:])
	mux, _ := pageWireFixture(t, src)
	offset := block
	for j, key := range chunkKeys(src[block:]) {
		chunk := src[offset : offset+key.length]
		if offset%4096 != 0 {
			var hashes []byte
			for k := 0; k < len(chunk); k += 4096 {
				sum := sha256.Sum256(chunk[k:min(k+4096, len(chunk))])
				hashes = append(hashes, sum[:]...)
			}
			id := "1/" + strconv.Itoa(j)
			checkPageWire(t, mux, "pages/"+id, 200, hashes)
			last := (len(chunk) - 1) / 4096
			mask := make([]byte, last/8+1)
			mask[last/8] = 1 << (last % 8)
			checkPageWire(t, mux, "data/"+id+"/"+hex.EncodeToString(mask), 200, chunk[last*4096:])
			return
		}
		offset += key.length
	}
	t.Fatal("expected an unaligned chunk")
}

func TestSalvagePagesWireLimits(t *testing.T) {
	// This constant run gives one full 1 MiB v1 chunk, then a one-byte tail.
	src := make([]byte, 1<<20+1)
	src[len(src)-1] = 73
	if keys := chunkKeys(src); len(keys) != 2 || keys[0].length != 1<<20 {
		t.Fatal("expected max-size cut")
	}
	mux, _ := pageWireFixture(t, src)
	h := sha256.Sum256(src[:4096])
	checkPageWire(t, mux, "pages/0/0", 200, bytes.Repeat(h[:], 256))
	checkPageWire(t, mux, "data/0/0/"+strings.Repeat("ff", 32), 200, src[:1<<20])
	checkPageWire(t, mux, "data/0/0/"+strings.Repeat("00", 31)+"80", 200, src[255*4096:1<<20])
	last := src[1<<20:]
	h = sha256.Sum256(last)
	checkPageWire(t, mux, "pages/0/1", 200, h[:])
	checkPageWire(t, mux, "data/0/1/01", 200, last)
	checkPageWire(t, mux, "data/0/1/02", 400, nil)
	checkPageWire(t, mux, "pages/0/2", 404, nil)
}

func TestSalvagePagesWireRejectInvalid(t *testing.T) {
	mux, _ := pageWireFixture(t, make([]byte, 8*4096+1))
	for _, path := range []string{"pages/0/1", "pages/1/0", "pages/-1/0", "pages/0/-1", "data/0/1/0100",
		"pages/00/0", "pages/0/+1", "pages/0/64", "pages/0/9999999999999999999999", "pages/a/b",
		"pages/0/0/1", "data/0/0/", "data/0/0"} {
		checkPageWire(t, mux, path, 404, nil)
	}
	for _, bits := range []string{"00", "0000", "1", "010", "01", "0002", "0102", "01ff", "0x01", "010000", "xx00", strings.Repeat("01", 33)} {
		checkPageWire(t, mux, "data/0/0/"+bits, 400, nil)
	}
	w := httptest.NewRecorder()
	mux.ServeHTTP(w, httptest.NewRequest("POST", "/salvage/v2/pages/0/0", nil))
	if w.Code != http.StatusMethodNotAllowed {
		t.Fatalf("POST: got %d", w.Code)
	}
	empty, _ := pageWireFixture(t, nil)
	checkPageWire(t, empty, "pages/0/0", 404, nil)
}

func TestSalvagePagesWireChanged(t *testing.T) {
	for _, kind := range []string{"unrequested byte", "shorter", "longer"} {
		t.Run(kind, func(t *testing.T) {
			src := make([]byte, 4096+5)
			mux, f := pageWireFixture(t, src)
			checkPageWire(t, mux, "data/0/0/01", 200, src[:4096])
			var err error
			switch kind {
			case "unrequested byte":
				_, err = f.WriteAt([]byte{1}, 4096)
			case "shorter":
				err = f.Truncate(4096)
			case "longer":
				err = f.Truncate(8192)
			}
			if err != nil {
				t.Fatal(err)
			}
			checkPageWire(t, mux, "pages/0/0", 409, nil)
			checkPageWire(t, mux, "data/0/0/01", 409, nil)
		})
	}
}

func TestSalvagePagesWireMaskWidths(t *testing.T) {
	// Sweep every legal map size, including all padding-bit counts. Place
	// the only selected byte at the start of a one-byte final page.
	b := make([]byte, 1<<20)
	for pages := 1; pages <= 256; pages++ {
		last := pages - 1
		chunk := b[:last*4096+1]
		chunk[0] = 0
		chunk[len(chunk)-1] = 93
		mask := make([]byte, last/8+1)
		mask[last/8] = 1 << (last % 8)
		if got := selectSalvagePages(chunk, hex.EncodeToString(mask)); len(got) != 1 || got[0] != 93 {
			t.Fatalf("lost tail for %d pages", pages)
		}
		for k := pages; k < 8*len(mask); k++ {
			mask[last/8] = (1 << (last % 8)) | (1 << (k % 8))
			if len(selectSalvagePages(chunk, hex.EncodeToString(mask))) != 0 {
				t.Fatalf("accepted padding bit %d with %d pages", k, pages)
			}
		}
	}
}
