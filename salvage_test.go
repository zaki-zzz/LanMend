package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"math/rand"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"sync/atomic"
	"testing"

	fastcdc "github.com/jotfs/fastcdc-go"
)

func seedRoot(t *testing.T) string {
	t.Helper()
	dir := t.TempDir()
	for _, k := range []string{"HOME", "APPDATA", "XDG_CONFIG_HOME"} {
		t.Setenv(k, dir)
	}
	return dir
}

type seedMeter struct {
	http.ResponseWriter
	sent *atomic.Int64
}

func (m seedMeter) Write(b []byte) (int, error) {
	m.sent.Add(int64(len(b)))
	return m.ResponseWriter.Write(b)
}

type seedServer struct {
	manifest                Manifest
	code                    string
	payload, maps, requests atomic.Int64
}

func testSeedServer(t *testing.T, dir string, source []byte) *seedServer {
	t.Helper()
	path := filepath.Join(dir, "source")
	if err := os.WriteFile(path, source, 0600); err != nil {
		t.Fatal(err)
	}
	f, err := regular(path)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { f.Close() })
	m, err := scan(f)
	if err != nil {
		t.Fatal(err)
	}
	s := &seedServer{manifest: m}
	mux := http.NewServeMux()
	mountSalvage(mux, f, m)
	mux.HandleFunc("GET /manifest", func(w http.ResponseWriter, r *http.Request) { json.NewEncoder(w).Encode(m) })
	token := "test-synthetic-loopback-only"
	server := httptest.NewTLSServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("Authorization") != "Bearer "+token {
			http.NotFound(w, r)
			return
		}
		switch {
		case strings.HasPrefix(r.URL.Path, salvageRoute+"data/"), strings.HasPrefix(r.URL.Path, salvagePagesRoute+"data/"):
			s.requests.Add(1)
			w = seedMeter{w, &s.payload}
		case strings.HasPrefix(r.URL.Path, salvageRoute+"map/"), strings.HasPrefix(r.URL.Path, salvagePagesRoute+"pages/"):
			w = seedMeter{w, &s.maps}
		case r.URL.Path != "/manifest":
			t.Errorf("unexpected route: %s", r.URL.Path)
			http.NotFound(w, r)
			return
		}
		mux.ServeHTTP(w, r)
	}))
	t.Cleanup(server.Close)
	s.code = strings.TrimPrefix(server.URL, "https://") + "#" + digest(server.Certificate().Raw) + "#" + token
	return s
}

func seedFixture(n int) []byte {
	b := make([]byte, n)
	rand.New(rand.NewSource(1019)).Read(b)
	return b
}

func seedRun(s *seedServer, dest string, opts receiveOptions) (Receipt, error) {
	return transferWith(context.Background(), s.code, dest, func(int64, int64) {}, opts)
}

func TestSeedLabTLS(t *testing.T) {
	dir := seedRoot(t)
	donor, dest := filepath.Join(dir, "old"), filepath.Join(dir, "new")
	data := seedFixture(16 << 20)
	if err := os.WriteFile(donor, data, 0600); err != nil {
		t.Fatal(err)
	}
	s := testSeedServer(t, dir, append([]byte{0xa5}, data...))
	if s.manifest.Sum != "59f355a0c2756c92b2d44724eeee9472146aa62228a30d3a3a4b91b39892f092" ||
		digest(data) != "22d2143492711af976c906680f12499510092b8f4c71ef0632f390df143aefef" {
		t.Fatal("fixture drift")
	}
	selection := &seedSelection{paths: []string{donor}}
	opts := receiveOptions{seeds: selection, review: func(context.Context, Receipt) error { return errPlanOnly }}
	if _, err := seedRun(s, dest, opts); !errors.Is(err, errPlanOnly) {
		t.Fatal(err)
	}
	q := selection.quote
	if s.requests.Load() != 0 || q.Checkpoint != 0 || q.Copies[0] != q.Reused || q.MapBytes != s.maps.Load() ||
		q.MapBytes <= 0 || q.Received <= 0 || q.Received > 1<<20 {
		t.Fatalf("preview %+v", q)
	}
	db, err := ledger()
	if err != nil {
		t.Fatal(err)
	}
	for _, table := range []string{"jobs", "staging", "offline"} {
		var n int
		if err := db.QueryRow("SELECT count(*) FROM " + table).Scan(&n); err != nil || n != 0 {
			t.Fatal(table, n, err)
		}
	}
	db.Close()
	s.maps.Store(0)
	opts.review = func(_ context.Context, r Receipt) error {
		if r != q.Receipt || s.requests.Load() != 0 {
			t.Fatal("payload before approval")
		}
		return nil
	}
	out, err := seedRun(s, dest, opts)
	if err != nil || out != q.Receipt || s.payload.Load() != 371463 || s.requests.Load() != 1 || s.payload.Load() != out.Received || s.maps.Load() != q.MapBytes || out.Reused+out.Received != s.manifest.Size {
		t.Fatal(out, q, err)
	}
	saved, err := os.ReadFile(dest)
	if err != nil || digest(saved) != s.manifest.Sum {
		t.Fatal("output")
	}
	t.Logf("target=%d reused=%d sent=%d maps=%d requests=%d", len(saved), out.Reused, s.payload.Load(), s.maps.Load(), s.requests.Load())
}

func TestSeedReviewAndMutation(t *testing.T) {
	for _, mode := range []string{"changed donor", "cancel", "overwrite", "missing review", "changed source"} {
		t.Run(mode, func(t *testing.T) {
			dir := seedRoot(t)
			orig := seedFixture(2 << 20)
			s := testSeedServer(t, dir, orig)
			donor, dest := filepath.Join(dir, "old"), filepath.Join(dir, "result")
			data := orig
			if mode == "changed source" {
				data = orig[:1]
			}
			if err := os.WriteFile(donor, data, 0600); err != nil {
				t.Fatal(err)
			}
			opts := receiveOptions{seeds: &seedSelection{paths: []string{donor}}, review: func(context.Context, Receipt) error {
				switch mode {
				case "cancel":
					return context.Canceled
				case "overwrite":
					return os.WriteFile(dest, []byte("keep"), 0600)
				case "changed donor":
					return os.WriteFile(donor, []byte("new"), 0600)
				case "changed source":
					return os.WriteFile(filepath.Join(dir, "source"), []byte("new"), 0600)
				}
				return nil
			}}
			if mode == "missing review" {
				opts.review = nil
			}
			_, err := seedRun(s, dest, opts)
			if err == nil || (mode != "changed source" && s.requests.Load() != 0) {
				t.Fatal("unsafe success or retry", mode, err)
			}
			if mode == "changed donor" && !errors.Is(err, errSeedChanged) {
				t.Fatal(err)
			}
			b, e := os.ReadFile(dest)
			if mode == "overwrite" {
				if e != nil || string(b) != "keep" {
					t.Fatal("existing destination lost")
				}
			} else if !os.IsNotExist(e) {
				t.Fatal("unexpected output")
			}
		})
	}
}

func TestSeedCheckpointUnion(t *testing.T) {
	dir := seedRoot(t)
	data := seedFixture(3 * block)
	s := testSeedServer(t, dir, data)
	old, dest, donor := filepath.Join(dir, "old"), filepath.Join(dir, "result"), filepath.Join(dir, "copy")
	if err := os.WriteFile(donor, data[block:], 0600); err != nil {
		t.Fatal(err)
	}
	db, err := ledger()
	if err != nil {
		t.Fatal(err)
	}
	if _, err = db.Exec("CREATE TABLE staging (path TEXT, hash TEXT, nonce TEXT, PRIMARY KEY(path,hash))"); err != nil {
		t.Fatal(err)
	}
	for i, path := range []string{old, dest} {
		name := "copy" + strconv.Itoa(i)
		root := filepath.Join(dir, ".relay-"+name)
		if err = os.Mkdir(root, 0700); err != nil {
			t.Fatal(err)
		}
		if _, err = db.Exec("INSERT INTO staging VALUES(?,?,?)", path, s.manifest.Sum, name); err != nil {
			t.Fatal(err)
		}
		if err = saveBlock(filepath.Join(root, strconv.Itoa(i)), data[i*block:(i+1)*block]); err != nil {
			t.Fatal(err)
		}
	}
	db.Close()
	selection := &seedSelection{paths: []string{donor}}
	opts := receiveOptions{from: old, seeds: selection, review: func(context.Context, Receipt) error { return nil }}
	out, err := seedRun(s, dest, opts)
	if err != nil || out.Received != 0 || out.Reused != 3*block || selection.quote.Checkpoint != 2*block ||
		selection.quote.Copies[0] != block || s.requests.Load() != 0 || s.maps.Load() != 0 {
		t.Fatal(err, out, selection.quote)
	}
	before, e := os.ReadFile(filepath.Join(dir, ".relay-copy0", "0"))
	if e != nil || !bytes.Equal(before, data[:block]) {
		t.Fatal("source checkpoint changed")
	}
}

func TestSeedMapBounds(t *testing.T) {
	for _, n := range []int{1, minPiece, minPiece + 1, block} {
		input := seedFixture(n)
		keys := chunkKeys(input)
		c, err := fastcdc.NewChunker(bytes.NewReader(input), fastcdc.Options{AverageSize: 256 << 10})
		if err != nil {
			t.Fatal(err)
		}
		for _, k := range keys {
			chunk, err := c.Next()
			if err != nil || chunk.Length != k.length || fmt.Sprintf("%x", k.sum) != digest(chunk.Data) {
				t.Fatal("cut changed")
			}
		}
		if _, err = c.Next(); err != io.EOF {
			t.Fatal(err)
		}
		raw := encodeMap(keys)
		if _, err = decodeMap(raw, n); err != nil {
			t.Fatal(err)
		}
		for _, bad := range [][]byte{nil, raw[1:], make([]byte, maxMap+wirePiece), make([]byte, wirePiece), append(append([]byte{}, raw...), raw...)} {
			if _, err := decodeMap(bad, n); err == nil {
				t.Fatal("invalid map accepted")
			}
		}
	}
}

func TestSeedMaskAndBadPayload(t *testing.T) {
	dir := seedRoot(t)
	f, err := os.CreateTemp(dir, "data")
	if err != nil {
		t.Fatal(err)
	}
	defer f.Close()
	if _, err = f.Write([]byte("abc")); err != nil {
		t.Fatal(err)
	}
	m := Manifest{Size: 3, Sum: digest([]byte("abc")), Blocks: []string{digest([]byte("abc"))}}
	mux := http.NewServeMux()
	mountSalvage(mux, f, m)
	for _, path := range []string{"data/0/0", "data/0/2", "data/0/10000000000000000", "map/1", "map/-1"} {
		w := httptest.NewRecorder()
		mux.ServeHTTP(w, httptest.NewRequest("GET", salvageRoute+path, nil))
		if w.Code == 200 {
			t.Fatal("invalid request succeeded", path)
		}
	}
	p := seedPlan{blocks: [][]seedPart{{{seedKey: chunkKeys([]byte("abc"))[0]}}}}
	for _, input := range []string{"abc1", "aac", ""} {
		if _, _, err := p.load(context.Background(), 0, func(string, int64) ([]byte, error) { return []byte(input), nil }); !errors.Is(err, errSeedMap) {
			t.Fatal(err)
		}
	}
}
