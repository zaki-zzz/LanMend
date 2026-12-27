package main

import (
	"io"
	"net/http"
	"strconv"
	"strings"
	"sync"
)

// Counts body bytes accepted by the HTTP writer, not TLS traffic or durable data.
type fieldSent struct {
	Payload, Maps, Manifests, Cuts int64
}

type fieldMeter struct {
	mu     sync.Mutex
	phases map[string]fieldSent
}

func (m *fieldMeter) snapshot() map[string]fieldSent {
	m.mu.Lock()
	defer m.mu.Unlock()
	out := make(map[string]fieldSent, 4)
	for _, phase := range []string{"baseline", "cut", "resume", "salvage"} {
		out[phase] = m.phases[phase]
	}
	return out
}

// The field sender offers exactly 64 whole blocks. Only admit canonical
// request paths produced by the receiver for that sample.
func fieldRoute(path string) (kind string, index int) {
	if path == "/manifest" {
		return "manifest", 0
	}
	var number string
	switch {
	case strings.HasPrefix(path, "/block/"):
		kind, number = "block", strings.TrimPrefix(path, "/block/")
	case strings.HasPrefix(path, "/salvage/v1/map/"):
		kind, number = "map", strings.TrimPrefix(path, "/salvage/v1/map/")
	case strings.HasPrefix(path, "/salvage/v1/data/"):
		var bits string
		number, bits, _ = strings.Cut(strings.TrimPrefix(path, "/salvage/v1/data/"), "/")
		mask, err := strconv.ParseUint(bits, 16, 64)
		if err != nil || mask == 0 || strconv.FormatUint(mask, 16) != bits {
			return "", 0
		}
		kind = "data"
	default:
		return "", 0
	}
	i, err := strconv.Atoi(number)
	if err != nil || i < 0 || i >= 64 || strconv.Itoa(i) != number {
		return "", 0
	}
	return kind, i
}

// Installed only behind the trial sender's normal invitation check.
func (m *fieldMeter) wrap(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		phase := r.Header.Get("X-LanMend-Field")
		if r.Method != http.MethodGet || len(r.Header.Values("X-LanMend-Field")) != 1 ||
			r.URL.RawQuery != "" || r.URL.ForceQuery || r.URL.EscapedPath() != r.URL.Path {
			http.NotFound(w, r)
			return
		}
		switch phase {
		case "baseline", "cut", "resume", "salvage":
		default:
			http.NotFound(w, r)
			return
		}
		kind, index := fieldRoute(r.URL.Path)
		if kind == "" || (kind == "block" && phase == "salvage") ||
			((kind == "map" || kind == "data") && phase != "salvage") {
			http.NotFound(w, r)
			return
		}
		writer := &fieldWriter{ResponseWriter: w, meter: m, phase: phase, kind: kind,
			interrupt: phase == "cut" && kind == "block" && index >= 32}
		next.ServeHTTP(writer, r)
	})
}

type fieldWriter struct {
	http.ResponseWriter
	meter                *fieldMeter
	phase, kind          string
	status               int
	interrupt, shortened bool
	written              int
}

func (w *fieldWriter) WriteHeader(code int) {
	if w.status == 0 && code >= 200 {
		w.status = code
	}
	w.ResponseWriter.WriteHeader(code)
}

func (w *fieldWriter) Write(p []byte) (int, error) {
	if w.status == 0 {
		w.status = http.StatusOK
	}
	if w.status != http.StatusOK {
		return w.ResponseWriter.Write(p)
	}
	// Leave Content-Length untouched. Returning after a short body makes the
	// real HTTP client observe unexpected EOF instead of a successful pause.
	trim := w.interrupt && len(p) > (2<<20)-w.written
	if trim {
		p = p[:(2<<20)-w.written]
	}
	n, err := w.ResponseWriter.Write(p)
	w.written += n
	w.meter.mu.Lock()
	if w.meter.phases == nil {
		w.meter.phases = make(map[string]fieldSent)
	}
	s := w.meter.phases[w.phase]
	switch w.kind {
	case "manifest":
		s.Manifests += int64(n)
	case "map":
		s.Maps += int64(n)
	default:
		s.Payload += int64(n)
	}
	if trim && !w.shortened {
		s.Cuts++
		w.shortened = true
	}
	w.meter.phases[w.phase] = s
	w.meter.mu.Unlock()
	if trim && err == nil {
		err = io.ErrShortWrite
	}
	return n, err
}
