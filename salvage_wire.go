package main

import (
	"crypto/sha256"
	"encoding/binary"
	"errors"
	"net/http"
	"os"
	"strconv"

	fastcdc "github.com/jotfs/fastcdc-go"
)

const (
	minPiece     = 64 << 10
	maxPiece     = 1 << 20
	wirePiece    = 4 + sha256.Size
	maxMap       = (block / minPiece) * wirePiece
	salvageRoute = "/salvage/v1/"
)

var errSeedMap = errors.New("missing or invalid recovery map; use a compatible sender")
var errSeedChanged = errors.New("a local copy changed; review recovery again")

// NewChunker in v0.2.0 initializes a global table even for seed zero.
// Call it once at startup. Cut never touches the stream buffer or cursor.
var cutter = func() *fastcdc.Chunker {
	c, err := fastcdc.NewChunker(nil, fastcdc.Options{
		MinSize: minPiece, AverageSize: 256 << 10, MaxSize: maxPiece, Normalization: 2,
	})
	if err != nil {
		panic(err)
	}
	return c
}()

type seedKey struct {
	sum    [sha256.Size]byte
	length int
}

func chunkKeys(data []byte) []seedKey {
	var keys []seedKey
	for len(data) > 0 {
		n := cutter.Cut(data)
		keys = append(keys, seedKey{sha256.Sum256(data[:n]), n})
		data = data[n:]
	}
	return keys
}

func encodeMap(keys []seedKey) []byte {
	raw := make([]byte, 0, len(keys)*wirePiece)
	for _, k := range keys {
		raw = binary.BigEndian.AppendUint32(raw, uint32(k.length))
		raw = append(raw, k.sum[:]...)
	}
	return raw
}

func decodeMap(raw []byte, n int) ([]seedKey, error) {
	if n <= 0 || n > block || len(raw) == 0 || len(raw) > maxMap || len(raw)%wirePiece != 0 {
		return nil, errSeedMap
	}
	keys := make([]seedKey, 0, len(raw)/wirePiece)
	for len(raw) > 0 {
		size := int(binary.BigEndian.Uint32(raw))
		if size <= 0 || size > maxPiece || size > n || (size < minPiece && len(raw) > wirePiece) {
			return nil, errSeedMap
		}
		keys = append(keys, seedKey{[32]byte(raw[4:wirePiece]), size})
		n -= size
		raw = raw[wirePiece:]
	}
	if n != 0 {
		return nil, errSeedMap
	}
	return keys, nil
}

// Both routes live behind the invitation check and use only block indices.
// Never accept a filesystem path, an arbitrary offset or a chunk size.
func mountSalvage(mux *http.ServeMux, f *os.File, m Manifest) {
	mountSalvagePages(mux, f, m)
	serve := func(w http.ResponseWriter, r *http.Request) {
		i, err := strconv.Atoi(r.PathValue("i"))
		if err != nil || i < 0 || i >= len(m.Blocks) {
			http.NotFound(w, r)
			return
		}
		b := make([]byte, pieceAt(m, i).size)
		if _, err = f.ReadAt(b, int64(i)*block); err != nil || digest(b) != m.Blocks[i] {
			http.Error(w, "source changed", http.StatusConflict)
			return
		}
		keys := chunkKeys(b)
		data := encodeMap(keys)
		if text := r.PathValue("bits"); text != "" {
			mask, err := strconv.ParseUint(text, 16, 64)
			if err != nil || mask == 0 || mask>>len(keys) != 0 {
				http.Error(w, "invalid selection", http.StatusBadRequest)
				return
			}
			// Compact in place, retaining the original order.
			data = b[:0]
			for j, k := range keys {
				if mask&(uint64(1)<<j) != 0 {
					data = append(data, b[:k.length]...)
				}
				b = b[k.length:]
			}
		}
		w.Header().Set("Content-Type", "application/octet-stream")
		w.Header().Set("Content-Length", strconv.Itoa(len(data)))
		w.Write(data)
	}
	mux.HandleFunc("GET "+salvageRoute+"map/{i}", serve)
	mux.HandleFunc("GET "+salvageRoute+"data/{i}/{bits}", serve)
}
