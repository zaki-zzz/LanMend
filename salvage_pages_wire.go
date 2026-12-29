package main

import (
	"crypto/sha256"
	"encoding/hex"
	"net/http"
	"os"
	"strconv"
)

const (
	salvagePagesRoute = "/salvage/v2/"
	salvagePageSize   = 4096
)

// A chunk has at most 256 pages. A map is the raw concatenation of their
// SHA-256 digests. The last page is hashed at its actual length.
func salvagePageMap(chunk []byte) []byte {
	raw := make([]byte, 0, ((len(chunk)+salvagePageSize-1)/salvagePageSize)*sha256.Size)
	for len(chunk) > 0 {
		n := min(len(chunk), salvagePageSize)
		sum := sha256.Sum256(chunk[:n])
		raw = append(raw, sum[:]...)
		chunk = chunk[n:]
	}
	return raw
}

// Compact the selected pages in place in the request's private block.
// Byte k encodes pages 8k through 8k+7, least significant bit first.
func selectSalvagePages(chunk []byte, bits string) []byte {
	pages := (len(chunk) + salvagePageSize - 1) / salvagePageSize
	if pages == 0 || len(bits) != 2*((pages+7)/8) {
		return nil
	}
	mask, err := hex.DecodeString(bits)
	if err != nil {
		return nil
	}
	if used := pages % 8; used != 0 && mask[len(mask)-1]>>used != 0 {
		return nil
	}
	out := chunk[:0]
	for i := 0; i < pages; i++ {
		if mask[i/8]&(1<<(i%8)) != 0 {
			start := i * salvagePageSize
			out = append(out, chunk[start:min(start+salvagePageSize, len(chunk))]...)
		}
	}
	return out
}

// Both endpoints sit behind the same invitation check as v1. Resolve a
// chunk by replaying the v1 cuts from the start of its verified block.
func mountSalvagePages(mux *http.ServeMux, f *os.File, m Manifest) {
	serve := func(w http.ResponseWriter, r *http.Request) {
		i, errI := strconv.Atoi(r.PathValue("i"))
		j, errJ := strconv.Atoi(r.PathValue("j"))
		if errI != nil || i < 0 || i >= len(m.Blocks) || strconv.Itoa(i) != r.PathValue("i") ||
			errJ != nil || j < 0 || j >= block/minPiece || strconv.Itoa(j) != r.PathValue("j") {
			http.NotFound(w, r)
			return
		}
		n := pieceAt(m, i).size
		info, err := f.Stat()
		if n <= 0 || err != nil || info.Size() != m.Size {
			http.Error(w, "source changed", http.StatusConflict)
			return
		}
		b := make([]byte, n)
		if _, err = f.ReadAt(b, int64(i)*block); err != nil || digest(b) != m.Blocks[i] {
			http.Error(w, "source changed", http.StatusConflict)
			return
		}
		for ; j > 0 && len(b) > 0; j-- {
			b = b[cutter.Cut(b):]
		}
		if len(b) == 0 {
			http.NotFound(w, r)
			return
		}
		chunk := b[:cutter.Cut(b)]
		var data []byte
		if bits := r.PathValue("bits"); bits != "" {
			data = selectSalvagePages(chunk, bits)
			if len(data) == 0 {
				http.Error(w, "invalid selection", http.StatusBadRequest)
				return
			}
		} else {
			data = salvagePageMap(chunk)
		}
		w.Header().Set("Content-Type", "application/octet-stream")
		w.Header().Set("Content-Length", strconv.Itoa(len(data)))
		w.Write(data)
	}
	mux.HandleFunc("GET "+salvagePagesRoute+"pages/{i}/{j}", serve)
	mux.HandleFunc("GET "+salvagePagesRoute+"data/{i}/{j}/{bits}", serve)
}
