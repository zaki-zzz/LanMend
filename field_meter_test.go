package main

import (
	"bytes"
	"errors"
	"io"
	"net/http"
	"net/http/httptest"
	"sync"
	"testing"
)

func fieldTestRequest(path, phase string) *http.Request {
	r := httptest.NewRequest(http.MethodGet, path, nil)
	r.Header.Set("X-LanMend-Field", phase)
	return r
}

func TestFieldMeterTruncatesRealTLSBody(t *testing.T) {
	var m fieldMeter
	body := bytes.Repeat([]byte{0x41}, 4<<20)
	h := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Length", "4194304")
		// Exercise partial writes across the cutoff as well as the one-write case.
		if r.URL.Path == "/block/63" {
			_, _ = w.Write(body[:1<<20])
			_, _ = w.Write(body[1<<20 : 3<<20])
			_, _ = w.Write(body[3<<20:])
		} else {
			_, _ = w.Write(body)
		}
	})
	s := httptest.NewTLSServer(m.wrap(h))
	defer s.Close()
	for _, tc := range []struct {
		phase, path string
		short       bool
	}{{"baseline", "/block/32", false}, {"cut", "/block/31", false},
		{"cut", "/block/32", true}, {"cut", "/block/63", true}, {"resume", "/block/63", false}} {
		req, err := http.NewRequest(http.MethodGet, s.URL+tc.path, nil)
		if err != nil {
			t.Fatal(err)
		}
		req.Header.Set("X-LanMend-Field", tc.phase)
		res, err := s.Client().Do(req)
		if err != nil {
			t.Fatal(err)
		}
		got, err := io.ReadAll(res.Body)
		res.Body.Close()
		n := len(body)
		var wantErr error
		if tc.short {
			n /= 2
			wantErr = io.ErrUnexpectedEOF
		}
		if res.StatusCode != http.StatusOK || res.ContentLength != int64(len(body)) ||
			!errors.Is(err, wantErr) || !bytes.Equal(got, body[:n]) {
			t.Fatalf("%s %s status=%d length=%d received=%d error=%v", tc.phase, tc.path, res.StatusCode, res.ContentLength, len(got), err)
		}
	}
	totals := m.snapshot()
	if totals["cut"] != (fieldSent{Payload: 8 << 20, Cuts: 2}) ||
		totals["baseline"] != (fieldSent{Payload: 4 << 20}) ||
		totals["resume"] != (fieldSent{Payload: 4 << 20}) {
		t.Fatalf("totals %v", totals)
	}
}

func TestFieldMeterRejectsUnknownRequests(t *testing.T) {
	var m fieldMeter
	h := m.wrap(http.HandlerFunc(func(http.ResponseWriter, *http.Request) { t.Fatal("unexpected handler call") }))
	reqs := []*http.Request{
		fieldTestRequest("/manifest", ""), fieldTestRequest("/block/32", "CUT"),
		fieldTestRequest("/other", "baseline"), fieldTestRequest("/manifest?x=1", "cut"),
		fieldTestRequest("/block/64", "cut"), fieldTestRequest("/block/-1", "cut"),
		fieldTestRequest("/block/032", "cut"), fieldTestRequest("/block/%33%32", "cut"),
		fieldTestRequest("/block/1", "salvage"), fieldTestRequest("/salvage/v1/map/1", "resume"),
		fieldTestRequest("/salvage/v1/data/0/0", "salvage"),
		fieldTestRequest("/salvage/v1/data/0/fffffffffffffffff", "salvage"),
		fieldTestRequest("/salvage/v1/data/1/1/", "salvage"),
	}
	repeated := fieldTestRequest("/manifest", "baseline")
	repeated.Header.Add("X-LanMend-Field", "cut")
	post := fieldTestRequest("/manifest", "baseline")
	post.Method = http.MethodPost
	for i, r := range append(reqs, repeated, post) {
		out := httptest.NewRecorder()
		h.ServeHTTP(out, r)
		if out.Code != http.StatusNotFound {
			t.Errorf("%d status %d", i, out.Code)
		}
	}
	totals := m.snapshot()
	if len(totals) != 4 {
		t.Fatal("missing phases")
	}
	for _, s := range totals {
		if s != (fieldSent{}) {
			t.Errorf("counts on rejected request %v", totals)
		}
	}
}

type fieldPartialSink struct{ *httptest.ResponseRecorder }

func (s fieldPartialSink) Write(p []byte) (int, error) {
	n, _ := s.ResponseRecorder.Write(p[:3])
	return n, io.ErrClosedPipe
}

func TestFieldMeterActualWritesAndErrors(t *testing.T) {
	var m fieldMeter
	out := httptest.NewRecorder()
	m.wrap(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		http.Error(w, "source changed", http.StatusConflict)
	})).ServeHTTP(out, fieldTestRequest("/block/32", "cut"))
	if out.Code != http.StatusConflict || out.Body.String() != "source changed\n" || m.snapshot()["cut"] != (fieldSent{}) {
		t.Fatal("error page was changed or counted as content")
	}
	m.wrap(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusOK)
		n, err := w.Write([]byte("more bytes"))
		if n != 3 || !errors.Is(err, io.ErrClosedPipe) {
			t.Fatal("short write error hidden")
		}
	})).ServeHTTP(fieldPartialSink{httptest.NewRecorder()}, fieldTestRequest("/block/5", "resume"))
	if m.snapshot()["resume"] != (fieldSent{Payload: 3}) {
		t.Fatal("must count only accepted bytes")
	}
}

func TestFieldMeterConcurrentSnapshots(t *testing.T) {
	var m fieldMeter
	h := m.wrap(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		_, _ = w.Write([]byte("12345"))
	}))
	var wg sync.WaitGroup
	for i := 0; i < 32; i++ {
		wg.Go(func() {
			for _, path := range []string{"/manifest", "/salvage/v1/map/1", "/salvage/v1/data/1/fe", "/salvage/v1/data/1/2"} {
				out := httptest.NewRecorder()
				h.ServeHTTP(out, fieldTestRequest(path, "salvage"))
				if out.Code != 200 || out.Body.String() != "12345" {
					t.Error("ordinary body changed")
				}
				m.snapshot()["salvage"] = fieldSent{Cuts: 1}
			}
		})
	}
	wg.Wait()
	if got := m.snapshot()["salvage"]; got != (fieldSent{Payload: 320, Maps: 160, Manifests: 160}) {
		t.Fatalf("inconsistent counts %+v", got)
	}
}
