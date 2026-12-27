package main

import (
	"context"
	"crypto/ed25519"
	"crypto/rand"
	"crypto/sha256"
	"crypto/tls"
	"crypto/x509"
	"database/sql"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	_ "github.com/mattn/go-sqlite3"
	"io"
	"math/big"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

const block = 4 << 20
const workers = 4

var errSenderCertificate = errors.New("wrong sender certificate")

type Manifest struct {
	Size   int64
	Sum    string
	Blocks []string
}
type Receipt struct {
	Sum              string
	Reused, Received int64
}

func digest(b []byte) string            { return fmt.Sprintf("%x", sha256.Sum256(b)) }
func scan(f *os.File) (Manifest, error) { return scanContext(context.Background(), f) }
func scanContext(ctx context.Context, f *os.File) (m Manifest, err error) {
	h := sha256.New()
	b := make([]byte, block)
	for {
		if err = ctx.Err(); err != nil {
			return m, err
		}
		n, e := io.ReadFull(f, b)
		if e != nil && e != io.ErrUnexpectedEOF && e != io.EOF {
			return m, e
		}
		if n > 0 {
			h.Write(b[:n])
			m.Blocks = append(m.Blocks, digest(b[:n]))
			m.Size += int64(n)
		}
		if e != nil {
			break
		}
	}
	m.Sum = hex.EncodeToString(h.Sum(nil))
	return
}
func regular(path string) (*os.File, error) {
	st, e := os.Lstat(path)
	if e != nil {
		return nil, e
	}
	if !st.Mode().IsRegular() {
		return nil, errors.New("regular file required")
	}
	f, e := os.Open(path)
	if e != nil {
		return nil, e
	}
	info, e := f.Stat()
	if e != nil || !os.SameFile(st, info) {
		f.Close()
		return nil, errors.New("file changed")
	}
	return f, nil
}
func offer(ctx context.Context, path, address string, ready func(string)) error {
	return offerWithMeter(ctx, path, address, ready, nil)
}

func offerWithMeter(ctx context.Context, path, address string, ready func(string), meter *fieldMeter) error {
	f, e := regular(path)
	if e != nil {
		return e
	}
	defer f.Close()
	m, e := scanContext(ctx, f)
	if e != nil {
		return e
	}
	pub, key, e := ed25519.GenerateKey(rand.Reader)
	if e != nil {
		return e
	}
	cert := &x509.Certificate{SerialNumber: big.NewInt(1), NotBefore: time.Now().Add(-time.Minute), NotAfter: time.Now().Add(time.Hour)}
	der, e := x509.CreateCertificate(rand.Reader, cert, cert, pub, key)
	if e != nil {
		return e
	}
	ln, e := tls.Listen("tcp", address, &tls.Config{MinVersion: tls.VersionTLS13, Certificates: []tls.Certificate{{Certificate: [][]byte{der}, PrivateKey: key}}})
	if e != nil {
		return e
	}
	defer ln.Close()
	secret := rand.Text()
	mux := http.NewServeMux()
	mux.HandleFunc("GET /manifest", func(w http.ResponseWriter, r *http.Request) { json.NewEncoder(w).Encode(m) })
	mountSalvage(mux, f, m)
	mux.HandleFunc("GET /block/{i}", func(w http.ResponseWriter, r *http.Request) {
		i, e := strconv.Atoi(r.PathValue("i"))
		if e != nil || i < 0 || i >= len(m.Blocks) {
			http.NotFound(w, r)
			return
		}
		b := make([]byte, block)
		n, e := f.ReadAt(b, int64(i)*block)
		if (e != nil && e != io.EOF) || digest(b[:n]) != m.Blocks[i] {
			http.Error(w, "source changed", 409)
			return
		}
		w.Header().Set("Content-Length", strconv.Itoa(n))
		w.Write(b[:n])
	})
	var authorized http.Handler = mux
	if meter != nil {
		if m.Size != fieldSize || m.Sum != trialDigest {
			return errTrialSource
		}
		authorized = meter.wrap(mux)
	}
	s := http.Server{ReadTimeout: 15 * time.Second, WriteTimeout: time.Minute, Handler: http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("Authorization") != "Bearer "+secret {
			http.NotFound(w, r)
			return
		}
		authorized.ServeHTTP(w, r)
	})}
	ctx, cancel := context.WithTimeout(ctx, time.Hour)
	defer cancel()
	go func() { <-ctx.Done(); s.Close() }()
	ready(ln.Addr().String() + "#" + digest(der) + "#" + secret)
	return s.Serve(ln)
}
func receive(ctx context.Context, code, path string, progress func(int64, int64)) (Receipt, error) {
	return receiveMode(ctx, code, path, progress, false)
}

// Only the opt-in rehearsal limits the worker queue. A normal resume checks
// every block, including those saved during the rehearsal.
func receiveMode(ctx context.Context, code, path string, progress func(int64, int64), trial bool) (Receipt, error) {
	return receiveWith(ctx, code, path, progress, receiveOptions{trial: trial})
}

func receiveWith(ctx context.Context, code, path string, progress func(int64, int64), opts receiveOptions) (Receipt, error) {
	ctx, cancel := context.WithCancel(ctx)
	defer cancel()
	trial := opts.trial
	var out Receipt
	a := strings.Split(strings.TrimSpace(code), "#")
	if len(a) != 3 || len(a[1]) != 64 || len(a[2]) < 20 {
		return out, errors.New("invalid invitation")
	}
	host, port, e := net.SplitHostPort(a[0])
	ip := net.ParseIP(host)
	p, pe := strconv.Atoi(port)
	if e != nil || pe != nil || p < 1 || p > 65535 || (!ip.IsPrivate() && !ip.IsLoopback()) {
		return out, errors.New("local IP required")
	}
	// Each invitation pins the exact ephemeral certificate in place of a public CA.
	tr := &http.Transport{TLSClientConfig: &tls.Config{MinVersion: tls.VersionTLS13, InsecureSkipVerify: true, VerifyConnection: func(cs tls.ConnectionState) error {
		if len(cs.PeerCertificates) != 1 || digest(cs.PeerCertificates[0].Raw) != a[1] {
			return errSenderCertificate
		}
		return nil
	}}}
	defer tr.CloseIdleConnections()
	c := http.Client{Transport: tr, Timeout: time.Minute, CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }}
	get := func(route string, limit int64) ([]byte, error) {
		req, e := http.NewRequestWithContext(ctx, "GET", "https://"+a[0]+route, nil)
		if e != nil {
			return nil, e
		}
		req.Header.Set("Authorization", "Bearer "+a[2])
		if phase, ok := ctx.Value(fieldPhaseKey{}).(string); ok {
			req.Header.Set("X-LanMend-Field", phase)
		}
		resp, e := c.Do(req)
		if e != nil {
			return nil, e
		}
		defer resp.Body.Close()
		if resp.StatusCode != 200 {
			return nil, errors.New(resp.Status)
		}
		if resp.ContentLength > limit {
			return nil, errors.New("oversize response")
		}
		if resp.ContentLength >= 0 {
			b := make([]byte, resp.ContentLength)
			_, e = io.ReadFull(resp.Body, b)
			return b, e
		}
		b, e := io.ReadAll(io.LimitReader(resp.Body, limit+1))
		if int64(len(b)) > limit {
			return nil, errors.New("oversize response")
		}
		return b, e
	}
	b, e := get("/manifest", 8<<20)
	if e != nil {
		return out, e
	}
	m, e := parseManifest(b)
	if e != nil {
		return out, e
	}
	if _, field := ctx.Value(fieldPhaseKey{}).(string); field && (m.Size != fieldSize || m.Sum != trialDigest) {
		return out, errTrialSource
	}
	limit := len(m.Blocks)
	if trial {
		if m.Size != 256<<20 || m.Sum != trialDigest {
			return out, errTrialSource
		}
		limit = len(m.Blocks) / 2
	}
	if _, e = os.Lstat(path); !os.IsNotExist(e) {
		return out, errors.New("choose an unused destination")
	}
	// Only reuse a directory registered on this device, never a name provided by a peer.
	openLedger := ledger
	if dir, ok := ctx.Value(configKey{}).(string); ok {
		openLedger = func() (*sql.DB, error) { return ledgerAt(dir) }
	}
	db, e := openLedger()
	if e != nil {
		return out, e
	}
	defer db.Close()
	if _, e = db.Exec("CREATE TABLE IF NOT EXISTS staging (path TEXT, hash TEXT, nonce TEXT, PRIMARY KEY(path,hash))"); e != nil {
		return out, e
	}
	if opts.compact {
		if trial || opts.seeds != nil || opts.previous || opts.from != "" || opts.review != nil {
			return out, errors.New("incompatible receive modes")
		}
		return receiveCompact(ctx, cancel, db, path, m, get, progress)
	}
	var active bool
	if e = db.QueryRowContext(ctx, "SELECT EXISTS(SELECT 1 FROM compact WHERE path=?)", path).Scan(&active); e != nil {
		return out, e
	}
	if active {
		return out, errUseCompact
	}
	var previous previousVersions
	var plan blockPlan
	var salvage seedPlan
	if opts.seeds != nil {
		if opts.review == nil || trial || opts.previous {
			return out, errSeeds
		}
		var src *os.Root
		if opts.from != "" {
			src, e = registeredRoot(ctx, db, opts.from, m.Sum)
			if e != nil {
				return out, e
			}
			if src == nil {
				return out, errNoCheckpoint
			}
			previous = previousVersions{src}
			defer previous.close()
		}
		defer salvage.close()
		if e = salvage.prepare(ctx, db, path, m, opts, src, get); e != nil {
			return out, e
		}
	} else if opts.from != "" {
		previous, plan, e = planFrom(ctx, db, opts.from, path, m, opts.review)
		if e != nil {
			return out, e
		}
		defer previous.close()
	}
	if _, e = db.Exec("INSERT OR IGNORE INTO staging VALUES(?,?,?)", path, m.Sum, rand.Text()); e != nil {
		return out, e
	}
	var nonce string
	if e = db.QueryRow("SELECT nonce FROM staging WHERE path=? AND hash=?", path, m.Sum).Scan(&nonce); e != nil {
		return out, e
	}
	if !filepath.IsLocal(nonce) || filepath.Base(nonce) != nonce {
		return out, errors.New("invalid cache")
	}
	dir := filepath.Join(filepath.Dir(path), ".relay-"+nonce)
	if e = os.Mkdir(dir, 0700); e != nil && !os.IsExist(e) {
		return out, e
	}
	st, e := os.Lstat(dir)
	if e != nil || !st.IsDir() {
		return out, errors.New("unsafe staging directory")
	}

	if plan != nil || opts.seeds != nil && len(previous) > 0 {
		original, err := previous[0].Stat(".")
		if err != nil || os.SameFile(original, st) {
			return out, errSameDestination
		}
	}
	if opts.previous && !trial {
		previous, e = findPrevious(ctx, db, path, m.Sum)
		if e != nil {
			return out, e
		}
		defer previous.close()
	}
	if e = rememberOffline(ctx, db, path, nonce, m); e != nil {
		return out, e
	}
	out.Sum = m.Sum
	var mu sync.Mutex
	e = runBlockWorkers(ctx, cancel, limit, func(i int) error {
		n := min(int64(block), m.Size-int64(i)*block)
		target := filepath.Join(dir, strconv.Itoa(i))
		var local int64
		reused, err := fetchVersion(ctx, previous, target, n, m.Blocks[i], func() ([]byte, error) {
			if opts.seeds != nil {
				data, count, err := salvage.load(ctx, i, get)
				local = count
				return data, err
			}
			if !plan.allows(i) {
				return nil, errCacheChanged
			}
			return get("/block/"+strconv.Itoa(i), n)
		})
		if err != nil {
			return err
		}
		mu.Lock()
		defer mu.Unlock()
		if reused {
			local = n
		}
		out.Reused += local
		out.Received += n - local
		progress(out.Reused+out.Received, m.Size)
		return nil
	})
	if e != nil {
		return out, e
	}
	if trial {
		return out, errTrialPaused
	}
	tmp, e := startAssembly(db, dir, nonce)
	if e != nil {
		return out, e
	}
	defer func() {
		finishAssembly(db, tmp, nonce)
		os.Remove(dir) // only when empty
	}()
	h := sha256.New()
	for i := range m.Blocks {
		if ctx.Err() != nil {
			return out, ctx.Err()
		}
		f, e := regular(filepath.Join(dir, strconv.Itoa(i)))
		if e != nil {
			return out, e
		}
		_, e = io.Copy(io.MultiWriter(tmp, h), io.LimitReader(f, block))
		f.Close()
		if e != nil {
			return out, e
		}
	}
	if hex.EncodeToString(h.Sum(nil)) != m.Sum {
		return out, errors.New("verification failed")
	}
	if e = tmp.Sync(); e != nil {
		return out, e
	}
	if e = tmp.Close(); e != nil {
		return out, e
	}
	if !tmp.unchanged() {
		return out, errors.New("assembly file changed")
	}
	if e = os.Link(tmp.Name(), path); e != nil {
		return out, e
	}
	db.Exec("DELETE FROM offline WHERE path=? AND nonce=?", path, nonce)
	for i := range m.Blocks {
		os.Remove(filepath.Join(dir, strconv.Itoa(i)))
	}
	return out, nil
}
func fetch(target string, n int64, sum string, load func() ([]byte, error)) (bool, error) {
	return fetchVersion(context.Background(), nil, target, n, sum, load)
}

func fetchVersion(ctx context.Context, previous previousVersions, target string, n int64, sum string, load func() ([]byte, error)) (bool, error) {
	if f, e := regular(target); e == nil {
		b, err := io.ReadAll(io.LimitReader(f, n+1))
		f.Close()
		if err == nil && int64(len(b)) == n && digest(b) == sum {
			return true, nil
		}
		if err = os.Remove(target); err != nil {
			return false, err
		}
	} else if !os.IsNotExist(e) {
		return false, e
	}
	for _, dir := range previous {
		if err := ctx.Err(); err != nil {
			return false, err
		}
		if b := oldBlock(dir, filepath.Base(target), n, sum); b != nil {
			return true, saveBlock(target, b)
		}
	}
	b, e := load()
	if e != nil {
		return false, e
	}
	if int64(len(b)) != n || digest(b) != sum {
		return false, errors.New("block mismatch")
	}
	return false, saveBlock(target, b)
}
func saveBlock(target string, b []byte) error {
	f, e := os.OpenFile(target, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	if e != nil {
		return e
	}
	defer f.Close()
	return persist(f, b)
}

type durableWriter interface {
	io.Writer
	Sync() error
}

func persist(f durableWriter, b []byte) error {
	n, err := f.Write(b)
	if err != nil {
		return err
	}
	if n != len(b) {
		return io.ErrShortWrite
	}
	return f.Sync()
}

// Both stores share the worker count, cancellation and first-error semantics.
func runBlockWorkers(ctx context.Context, cancel context.CancelFunc, limit int, job func(int) error) error {
	var wg sync.WaitGroup
	var next atomic.Int64
	var once sync.Once
	var failure error
	for w := 0; w < workers; w++ {
		wg.Go(func() {
			for ctx.Err() == nil {
				i := int(next.Add(1) - 1)
				if i >= limit {
					return
				}
				if err := job(i); err != nil {
					once.Do(func() { failure = err; cancel() })
					return
				}
			}
		})
	}
	wg.Wait()
	if failure != nil {
		return failure
	}
	return ctx.Err()
}
