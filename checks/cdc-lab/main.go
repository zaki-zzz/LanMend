package main

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	fastcdc "github.com/jotfs/fastcdc-go"
	"io"
	"math/rand"
	"os"
	"os/exec"
	"runtime"
	"strconv"
	"strings"
)

const size = 16 << 20
const half = size / 2
const block = 4 << 20

var opts = fastcdc.Options{MinSize: 64 << 10, AverageSize: 256 << 10, MaxSize: 1 << 20, Normalization: 2, BufSize: 2 << 20}

type piece struct {
	offset, length int
	hash           [32]byte
}
type result struct {
	FineBlocks   int     `json:"fine_basis_blocks,omitempty"`
	FineUnique   int     `json:"fine_unique_digests,omitempty"`
	Method       string  `json:"method"`
	Literal      int64   `json:"literal_file_bytes"`
	Reused       int64   `json:"reused_file_bytes"`
	SourceChunks int     `json:"source_chunks,omitempty"`
	BasisChunks  int     `json:"basis_chunks,omitempty"`
	CPU          float64 `json:"cpu_user_system_seconds"`
	SHA          string  `json:"output_sha256"`
	Sent         *int64  `json:"rsync_total_bytes_sent,omitempty"`
	Received     *int64  `json:"rsync_total_bytes_received,omitempty"`
	Stats        string  `json:"rsync_raw_stats,omitempty"`
	Error        string  `json:"error,omitempty"`
}
type row struct {
	Case        string   `json:"case"`
	SourceBytes int64    `json:"source_bytes"`
	BasisBytes  int64    `json:"basis_bytes"`
	SourceSHA   string   `json:"source_sha256"`
	BasisSHA    string   `json:"basis_sha256"`
	Results     []result `json:"results"`
}
type receipt struct {
	BaseRevision string          `json:"base_revision"`
	Go           string          `json:"go_version"`
	OS           string          `json:"os"`
	Arch         string          `json:"arch"`
	CPU          string          `json:"cpu_model"`
	RSyncVersion string          `json:"rsync_version"`
	FastCDC      string          `json:"fastcdc_version"`
	Options      fastcdc.Options `json:"fastcdc_options"`
	Seed         int64           `json:"fixture_seed"`
	Rows         []row           `json:"rows"`
}

func digest(path string) (string, error) {
	f, e := os.Open(path)
	if e != nil {
		return "", e
	}
	defer f.Close()
	h := sha256.New()
	_, e = io.Copy(h, f)
	return hex.EncodeToString(h.Sum(nil)), e
}
func copyN(dst io.Writer, src *os.File, offset, n int64) error {
	_, e := io.CopyN(dst, io.NewSectionReader(src, offset, n), n)
	return e
}
func fixture(path string, repetitive bool) error {
	f, e := os.Create(path)
	if e != nil {
		return e
	}
	defer f.Close()
	rng := rand.New(rand.NewSource(1019))
	buf := make([]byte, 16<<10)
	for i := 0; i < size/len(buf); i++ {
		if i == 0 || !repetitive {
			if _, e = rng.Read(buf); e != nil {
				return e
			}
		}
		if _, e = f.Write(buf); e != nil {
			return e
		}
	}
	return nil
}
func prepare(dir, name string) (string, string, error) {
	original, src, basis := dir+"/original", dir+"/source", dir+"/basis"
	if e := fixture(original, strings.Contains(name, "repetitive")); e != nil {
		return "", "", e
	}
	in, e := os.Open(original)
	if e != nil {
		return "", "", e
	}
	defer in.Close()
	s, e := os.Create(src)
	if e != nil {
		return "", "", e
	}
	if name == "seeded_shift_insert_full" {
		if _, e = s.Write([]byte{0xa5}); e != nil {
			return "", "", e
		}
	}
	if _, e = io.Copy(s, in); e != nil {
		return "", "", e
	}
	if e = s.Close(); e != nil {
		return "", "", e
	}
	if _, e = in.Seek(0, 0); e != nil {
		return "", "", e
	}
	b, e := os.Create(basis)
	if e != nil {
		return "", "", e
	}
	n := int64(size)
	if strings.Contains(name, "half") {
		n = half
	}
	if e = copyN(b, in, 0, n); e != nil {
		return "", "", e
	}
	if e = b.Close(); e != nil {
		return "", "", e
	}
	if strings.Contains(name, "last_edit") || name == "seeded_corrupt_full" {
		p, offset := src, int64(size-1)
		if name == "seeded_corrupt_full" {
			p = basis
			offset = half
		}
		f, err := os.OpenFile(p, os.O_RDWR, 0)
		if err != nil {
			return "", "", err
		}
		v := []byte{0}
		if _, err = f.ReadAt(v, offset); err == nil {
			v[0] ^= 1
			_, err = f.WriteAt(v, offset)
		}
		f.Close()
		if err != nil {
			return "", "", err
		}
	}
	return src, basis, nil
}
func chunks(f *os.File, method string) ([]piece, error) {
	if _, e := f.Seek(0, 0); e != nil {
		return nil, e
	}
	var result []piece
	if method == "fixed4MiB" || method == "aligned4KiB" {
		n := block
		if method == "aligned4KiB" {
			n = 4096
		}
		b := make([]byte, n)
		offset := 0
		for {
			n, e := io.ReadFull(f, b)
			if n > 0 {
				result = append(result, piece{offset, n, sha256.Sum256(b[:n])})
				offset += n
			}
			if e == io.EOF || e == io.ErrUnexpectedEOF {
				break
			}
			if e != nil {
				return nil, e
			}
		}
	} else {
		c, e := fastcdc.NewChunker(f, opts)
		if e != nil {
			return nil, e
		}
		for {
			p, e := c.Next()
			if e == io.EOF {
				break
			}
			if e != nil {
				return nil, e
			}
			result = append(result, piece{p.Offset, p.Length, sha256.Sum256(p.Data)})
		}
	}
	return result, nil
}
func model(srcPath, basisPath, outPath, method, want string) (result, error) {
	r := result{Method: method}
	start, e := cpu()
	if e != nil {
		return r, e
	}
	src, e := os.Open(srcPath)
	if e != nil {
		return r, e
	}
	defer src.Close()
	basis, e := os.Open(basisPath)
	if e != nil {
		return r, e
	}
	defer basis.Close()
	st, e := src.Stat()
	if e != nil {
		return r, e
	}
	out, e := os.Create(outPath)
	if e != nil {
		return r, e
	}
	e = assemble(src, basis, out, st.Size(), &r)
	closed := out.Close()
	if e != nil {
		return r, e
	}
	if closed != nil {
		return r, closed
	}
	r.SHA, e = digest(outPath)
	if e != nil {
		return r, e
	}
	end, e := cpu()
	if e != nil {
		return r, e
	}
	r.CPU = end - start
	if r.SHA != want {
		return r, fmt.Errorf("%s reconstructed SHA mismatch", method)
	}
	st, e = os.Stat(srcPath)
	if e != nil {
		return r, e
	}
	if r.Literal+r.Reused != st.Size() {
		return r, errors.New("model accounting mismatch")
	}
	return r, nil
}
func stat(s, label string) (int64, error) {
	for _, line := range strings.Split(s, "\n") {
		if strings.HasPrefix(line, label+": ") {
			v := strings.TrimSuffix(strings.TrimPrefix(line, label+": "), " bytes")
			return strconv.ParseInt(strings.ReplaceAll(v, ",", ""), 10, 64)
		}
	}
	return 0, fmt.Errorf("missing rsync %s", label)
}
func syncFile(src, basis, out, want string) (result, error) {
	r := result{Method: "rsync"}
	if _, e := exec.LookPath("rsync"); e != nil {
		r.Error = "unavailable: rsync not installed"
		return r, nil
	}
	b, e := os.Open(basis)
	if e != nil {
		return r, e
	}
	o, e := os.Create(out)
	if e != nil {
		b.Close()
		return r, e
	}
	_, e = io.Copy(o, b)
	b.Close()
	if e != nil {
		o.Close()
		return r, e
	}
	if e = o.Close(); e != nil {
		return r, e
	}
	cmd := exec.Command("rsync", "--no-whole-file", "--ignore-times", "--stats", src, out)
	cmd.Env = append(os.Environ(), "LC_ALL=C")
	raw, e := cmd.CombinedOutput()
	r.Stats = string(raw)
	if cmd.ProcessState != nil {
		r.CPU = (cmd.ProcessState.UserTime() + cmd.ProcessState.SystemTime()).Seconds()
	}
	if e != nil {
		return r, fmt.Errorf("rsync: %w: %s", e, raw)
	}
	if r.Literal, e = stat(string(raw), "Literal data"); e != nil {
		return r, e
	}
	if r.Reused, e = stat(string(raw), "Matched data"); e != nil {
		return r, e
	}
	sent, e := stat(string(raw), "Total bytes sent")
	if e != nil {
		return r, e
	}
	r.Sent = &sent
	received, e := stat(string(raw), "Total bytes received")
	if e != nil {
		return r, e
	}
	r.Received = &received
	r.SHA, e = digest(out)
	if e != nil {
		return r, e
	}
	if r.SHA != want {
		return r, errors.New("rsync reconstructed SHA mismatch")
	}
	s, e := os.Stat(src)
	if e != nil {
		return r, e
	}
	if r.Literal+r.Reused != s.Size() {
		return r, errors.New("rsync accounting mismatch")
	}
	return r, nil
}
func run() (receipt, error) {
	rec := receipt{BaseRevision: "92fd9cee9c2e97a0e6bb4f97af2c5196ef4e72f4", Go: runtime.Version(), OS: runtime.GOOS, Arch: runtime.GOARCH, FastCDC: "github.com/jotfs/fastcdc-go v0.2.0 (vendored, unmodified)", Options: opts, Seed: 1019, RSyncVersion: "unavailable"}

	if b, e := os.ReadFile("/proc/cpuinfo"); e == nil {
		for _, line := range strings.Split(string(b), "\n") {
			if strings.HasPrefix(line, "model name") {
				rec.CPU = strings.TrimSpace(strings.SplitN(line, ":", 2)[1])
				break
			}
		}
	}
	if b, e := exec.Command("rsync", "--version").Output(); e == nil {
		rec.RSyncVersion = strings.SplitN(string(b), "\n", 2)[0]
	}
	for _, name := range []string{"seeded_shift_insert_full", "repetitive_half_last_edit", "seeded_half_last_edit", "seeded_unchanged_full", "seeded_corrupt_full"} {
		dir, e := os.MkdirTemp("", "cdc-lab-")
		if e != nil {
			return rec, e
		}
		func() {
			defer os.RemoveAll(dir)
			source, basis, err := prepare(dir, name)
			if err != nil {
				e = err
				return
			}
			sr, err := os.Stat(source)
			if err != nil {
				e = err
				return
			}
			br, err := os.Stat(basis)
			if err != nil {
				e = err
				return
			}
			row := row{Case: name, SourceBytes: sr.Size(), BasisBytes: br.Size()}
			row.SourceSHA, err = digest(source)
			if err != nil {
				e = err
				return
			}
			row.BasisSHA, err = digest(basis)
			if err != nil {
				e = err
				return
			}
			for _, method := range []string{"fixed4MiB", "fastcdc", "union", "fineUnion", "rsync"} {
				out := dir + "/output-" + method
				var rr result
				if method == "rsync" {
					rr, err = syncFile(source, basis, out, row.SourceSHA)
				} else {
					rr, err = model(source, basis, out, method, row.SourceSHA)
				}
				if err != nil {
					rr.Error = err.Error()
					e = fmt.Errorf("%s %s: %w", name, method, err)
				}
				row.Results = append(row.Results, rr)
				if e != nil {
					break
				}
			}
			rec.Rows = append(rec.Rows, row)
		}()
		if e != nil {
			return rec, e
		}
	}
	return rec, nil
}
func main() {
	output := flag.String("out", "", "write JSON to file (default stdout)")
	source := flag.String("source", "", "local source file for the reconstruction comparison")
	basis := flag.String("basis", "", "local existing copy for the reconstruction comparison")
	flag.Parse()
	var rec any
	var e error
	if *source != "" || *basis != "" {
		if *source == "" || *basis == "" {
			fmt.Fprintln(os.Stderr, "supply both -source and -basis")
			os.Exit(2)
		}
		rec, e = compare(*source, *basis)
	} else {
		rec, e = run()
	}
	data, j := json.MarshalIndent(rec, "", "  ")
	if j != nil {
		fmt.Fprintln(os.Stderr, j)
		os.Exit(1)
	}
	data = append(data, '\n')
	if *output == "" {
		_, j = os.Stdout.Write(data)
	} else {
		var f *os.File
		f, j = os.OpenFile(*output, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0644)
		if j == nil {
			_, j = f.Write(data)
			closed := f.Close()
			if j == nil {
				j = closed
			}
		}
	}
	if j != nil {
		fmt.Fprintln(os.Stderr, j)
		os.Exit(1)
	}
	if e != nil {
		fmt.Fprintln(os.Stderr, e)
		os.Exit(1)
	}
}
