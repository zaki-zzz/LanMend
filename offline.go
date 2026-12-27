package main

import (
	"context"
	"database/sql"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strconv"
)

var (
	errNoOffline         = errors.New("no saved block list for this destination")
	errOfflineIncomplete = errors.New("some file data is still missing")
	errOfflineChanged    = errors.New("the file changed since the offline check")
	errOfflineMismatch   = errors.New("the assembled file failed verification")
	errOfflineDonor      = errors.New("choose a local regular file up to 256 GiB")
)

// Store only the last accepted manifest for this destination. In particular,
// do not persist the invitation, address, file chosen as donor or raw response.
const offlineSchema = "CREATE TABLE IF NOT EXISTS offline (path TEXT PRIMARY KEY, hash TEXT NOT NULL, nonce TEXT NOT NULL, manifest BLOB NOT NULL)"

func parseManifest(data []byte) (Manifest, error) {
	var m Manifest
	if len(data) > 8<<20 || json.Unmarshal(data, &m) != nil || m.Size < 0 || m.Size > 1<<38 || int64(len(m.Blocks)) != (m.Size+block-1)/block || len(m.Sum) != 64 {
		return Manifest{}, errors.New("bad manifest")
	}
	for _, hash := range m.Blocks {
		if _, err := hex.DecodeString(hash); err != nil || len(hash) != 64 {
			return Manifest{}, errors.New("bad block digest")
		}
	}
	if _, err := hex.DecodeString(m.Sum); err != nil {
		return Manifest{}, err
	}
	return m, nil
}

func rememberOffline(ctx context.Context, db *sql.DB, path, nonce string, m Manifest) error {
	b, err := json.Marshal(m)
	if err != nil {
		return err
	}
	_, err = db.ExecContext(ctx, "INSERT OR REPLACE INTO offline VALUES(?,?,?,?)", path, m.Sum, nonce, b)
	return err
}

func offlineRecord(ctx context.Context, db *sql.DB, path string) (Manifest, string, error) {
	var hash, nonce string
	var data []byte
	err := db.QueryRowContext(ctx, "SELECT hash,nonce,manifest FROM offline WHERE path=? AND length(manifest)<=?", path, 8<<20).Scan(&hash, &nonce, &data)
	if errors.Is(err, sql.ErrNoRows) {
		return Manifest{}, "", errNoOffline
	}
	if err != nil {
		return Manifest{}, "", err
	}
	m, err := parseManifest(data)
	if err != nil || m.Sum != hash {
		return Manifest{}, "", errNoOffline
	}
	var current string
	err = db.QueryRowContext(ctx, "SELECT nonce FROM staging WHERE path=? AND hash=?", path, hash).Scan(&current)
	if err != nil || current != nonce {
		return Manifest{}, "", errNoOffline
	}
	return m, nonce, nil
}

type offlineReport struct {
	Size                   int64
	Sum                    string
	Cached, Donor, Missing int64
}

// An offset is just a hint. Every read during assembly is checked again.
type localPiece struct {
	cache bool
	at    int64
}

type pieceKey struct {
	sum  string
	size int64
}

func pieceAt(m Manifest, i int) pieceKey {
	return pieceKey{m.Blocks[i], min(int64(block), m.Size-int64(i)*block)}
}

func (p localPiece) bytes(root *os.Root, f *os.File, k pieceKey, scratch []byte) ([]byte, error) {
	if p.cache {
		b := oldBlock(root, strconv.FormatInt(p.at, 10), k.size, k.sum)
		if b != nil {
			return b, nil
		}
	} else {
		b := scratch[:k.size]
		if n, err := f.ReadAt(b, p.at); err == nil && int64(n) == k.size && digest(b) == k.sum {
			return b, nil
		}
	}
	return nil, errOfflineChanged
}

// Search only an explicitly selected file. Two grids suffice for the parts
// before and after a single insertion or deletion. Content, not ordinal,
// identifies each whole block, so reordered and repeated blocks also work.
// A short last block is tried at its original offset and at the donor's EOF.
func scanDonor(ctx context.Context, f *os.File, size int64, m Manifest, need map[pieceKey]bool, found map[pieceKey]localPiece) error {
	buf := make([]byte, block)
	probe := func(offset, n int64) error {
		if err := ctx.Err(); err != nil {
			return err
		}
		if offset < 0 || offset+n > size || len(need) == 0 {
			return nil
		}
		b := buf[:n]
		if _, err := f.ReadAt(b, offset); err != nil {
			return err
		}
		key := pieceKey{digest(b), n}
		if need[key] {
			found[key] = localPiece{at: offset}
			delete(need, key)
		}
		return nil
	}
	if tail := m.Size % block; tail > 0 {
		if err := probe(size-tail, tail); err != nil {
			return err
		}
		if size != m.Size {
			if err := probe(m.Size-tail, tail); err != nil {
				return err
			}
		}
	}
	if tail := m.Size % block; tail > 0 && len(need) == 1 && need[pieceAt(m, len(m.Blocks)-1)] {
		return nil
	}
	shift := ((size-m.Size)%block + block) % block
	for _, start := range []int64{0, shift} {
		for at := start; at+block <= size && len(need) > 0; at += block {
			if err := probe(at, block); err != nil {
				return err
			}
		}
		if shift == 0 {
			break
		}
	}
	return nil
}

func offlineSources(ctx context.Context, root *os.Root, f *os.File, m Manifest) (offlineReport, map[pieceKey]localPiece, error) {
	q := offlineReport{Size: m.Size, Sum: m.Sum}
	found := make(map[pieceKey]localPiece)
	need := make(map[pieceKey]bool)
	for i := range m.Blocks {
		if err := ctx.Err(); err != nil {
			return q, nil, err
		}
		key := pieceAt(m, i)
		if _, ok := found[key]; ok {
			continue
		}
		if oldBlock(root, strconv.Itoa(i), key.size, key.sum) != nil {
			found[key] = localPiece{true, int64(i)}
			delete(need, key)
		} else {
			need[key] = true
		}
	}
	if f != nil {
		st, err := f.Stat()
		if err != nil || st.Size() < 0 || st.Size() > 1<<38 {
			return q, nil, errOfflineDonor
		}
		if err := scanDonor(ctx, f, st.Size(), m, need, found); err != nil {
			return q, nil, err
		}
	}
	for i := range m.Blocks {
		k := pieceAt(m, i)
		src, ok := found[k]
		switch {
		case !ok:
			q.Missing += k.size
		case src.cache:
			q.Cached += k.size
		default:
			q.Donor += k.size
		}
	}
	return q, found, ctx.Err()
}

// Keep only one output-sized working file. The regular receive path can
// reclaim it after a crash using the same assembly ownership record.
func publishOffline(ctx context.Context, db *sql.DB, path, nonce string, m Manifest, root *os.Root, f *os.File, found map[pieceKey]localPiece) error {
	dir := filepath.Join(filepath.Dir(path), ".relay-"+nonce)
	st, err := os.Lstat(dir)
	if err != nil || !st.IsDir() {
		return errOfflineChanged
	}
	opened, err := root.Stat(".")
	if err != nil || !os.SameFile(st, opened) {
		return errOfflineChanged
	}
	tmp, err := startAssembly(db, dir, nonce)
	if err != nil {
		return err
	}
	defer finishAssembly(db, tmp, nonce)
	scratch := make([]byte, block)
	for i := range m.Blocks {
		if err := ctx.Err(); err != nil {
			return err
		}
		k := pieceAt(m, i)
		part, ok := found[k]
		if !ok {
			return errOfflineIncomplete
		}
		b, err := part.bytes(root, f, k, scratch)
		if err != nil {
			return err
		}
		if _, err = tmp.Write(b); err != nil {
			return err
		}
	}
	if err = tmp.Sync(); err != nil {
		return err
	}
	if _, err = tmp.Seek(0, io.SeekStart); err != nil {
		return err
	}
	got, err := scanContext(ctx, tmp.File)
	if err != nil {
		return err
	}
	if got.Size != m.Size || got.Sum != m.Sum {
		return errOfflineMismatch
	}
	if err = tmp.Close(); err != nil {
		return err
	}
	if !tmp.unchanged() {
		return errOfflineChanged
	}
	if err = ctx.Err(); err != nil {
		return err
	}
	return os.Link(tmp.Name(), path)
}

func finishOffline(ctx context.Context, path, donor string, save bool, expected string) (offlineReport, error) {
	var q offlineReport
	path, err := filepath.Abs(path)
	if err != nil {
		return q, err
	}
	lock, err := lockJob(path)
	if err != nil {
		return q, err
	}
	defer lock.Close()
	if _, err = os.Lstat(path); !os.IsNotExist(err) {
		return q, errors.New("choose an unused destination")
	}
	db, err := ledger()
	if err != nil {
		return q, err
	}
	defer db.Close()
	m, nonce, err := offlineRecord(ctx, db, path)
	if err != nil {
		return q, err
	}
	if expected != "" && expected != m.Sum {
		return q, errOfflineChanged
	}
	root, err := registeredRoot(ctx, db, path, m.Sum)
	if err != nil {
		return q, err
	}
	if root == nil {
		return q, errNoCheckpoint
	}
	defer root.Close()
	var f *os.File
	if donor != "" {
		// A cache file is transient, so it cannot be offered as a file
		// that will survive cleanup. Account for aliases of its parent.
		parent, e := os.Stat(filepath.Dir(donor))
		current, r := root.Stat(".")
		if e != nil || r != nil || os.SameFile(parent, current) {
			return q, errOfflineDonor
		}
		f, err = regular(donor)
		if err != nil {
			return q, errOfflineDonor
		}
		defer f.Close()
	}
	q, found, err := offlineSources(ctx, root, f, m)
	if err != nil || !save {
		return q, err
	}
	if q.Missing > 0 {
		return q, errOfflineIncomplete
	}
	if err = publishOffline(ctx, db, path, nonce, m, root, f, found); err != nil {
		return q, err
	}
	// The verified destination is now visible. Cleanup never touches the
	// donor or any other checkpoint. A failed publication keeps all blocks.
	if _, err = db.Exec("INSERT OR REPLACE INTO jobs VALUES(?, 'verified',?,?)", path, m.Size, m.Size); err != nil {
		return q, fmt.Errorf("file saved, could not update history: %w", err)
	}
	db.Exec("DELETE FROM offline WHERE path=? AND nonce=?", path, nonce)
	for i := range m.Blocks {
		root.Remove(strconv.Itoa(i))
	}
	root.Close()
	os.Remove(filepath.Join(filepath.Dir(path), ".relay-"+nonce))
	return q, nil
}

func offlineCommand(ctx context.Context, args []string, out io.Writer) error {
	if len(args) < 2 || len(args) > 3 || args[1] == "" || (len(args) == 3 && args[2] == "") {
		return errors.New("usage: lanmend check-offline DEST [LOCAL_FILE] | finish-offline DEST [LOCAL_FILE]")
	}
	donor := ""
	if len(args) == 3 {
		donor = args[2]
	}
	q, err := finishOffline(ctx, args[1], donor, args[0] == "finish-offline", "")
	if err == nil || errors.Is(err, errOfflineIncomplete) {
		if e := json.NewEncoder(out).Encode(q); e != nil {
			return e
		}
	}
	return err
}
