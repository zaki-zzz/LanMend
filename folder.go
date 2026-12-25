package main

import (
	"archive/zip"
	"context"
	"errors"
	"fmt"
	"io"
	"io/fs"
	"os"
	"path/filepath"
	"strings"
)

// Snapshot the selected folder without executing or automatically extracting
// anything. Fixed ZIP metadata and lexical traversal keep retries repeatable.
func packFolder(ctx context.Context, src string, dst io.Writer) error {
	info, e := os.Lstat(src)
	if e != nil {
		return e
	}
	if !info.IsDir() || info.Mode()&os.ModeSymlink != 0 {
		return errors.New("select an ordinary directory")
	}
	root, e := os.OpenRoot(src)
	if e != nil {
		return e
	}
	defer root.Close()
	z := zip.NewWriter(dst)
	e = fs.WalkDir(root.FS(), ".", func(name string, entry fs.DirEntry, err error) error {
		if err != nil {
			return err
		}
		if ctx.Err() != nil {
			return ctx.Err()
		}
		if name == "." {
			return nil
		}
		if strings.ContainsAny(name, ":\\") || entry.Type()&os.ModeSymlink != 0 {
			return fmt.Errorf("unsupported link or path: %s", name)
		}
		if entry.IsDir() {
			_, err = z.CreateHeader(&zip.FileHeader{Name: name + "/", Method: zip.Store})
			return err
		}
		meta, err := entry.Info()
		if err != nil {
			return err
		}
		if !meta.Mode().IsRegular() {
			return fmt.Errorf("unsupported file: %s", name)
		}
		f, err := root.Open(filepath.FromSlash(name))
		if err != nil {
			return err
		}
		defer f.Close()
		actual, err := f.Stat()
		if err != nil || !os.SameFile(meta, actual) {
			return errors.New("source changed")
		}
		w, err := z.CreateHeader(&zip.FileHeader{Name: name, Method: zip.Store})
		if err != nil {
			return err
		}
		n, err := io.Copy(w, cancellable{ctx, f})
		if err != nil {
			return err
		}
		end, err := f.Stat()
		if err != nil || n != meta.Size() || !meta.ModTime().Equal(end.ModTime()) {
			return errors.New("source changed")
		}
		return nil
	})
	if e != nil {
		return e
	}
	return z.Close()
}

type cancellable struct {
	ctx context.Context
	r   io.Reader
}

func (r cancellable) Read(b []byte) (int, error) {
	if e := r.ctx.Err(); e != nil {
		return 0, e
	}
	return r.r.Read(b)
}

func shareFolder(ctx context.Context, src, ip string, ready func(string)) error {
	root, e := filepath.EvalSymlinks(src)
	if e != nil {
		return e
	}
	root, e = filepath.Abs(root)
	if e != nil {
		return e
	}
	tmp, e := filepath.EvalSymlinks(os.TempDir())
	if e != nil {
		return e
	}
	if rel, err := filepath.Rel(root, tmp); err == nil && filepath.IsLocal(rel) {
		return errors.New("choose a folder outside the temporary file's ancestors")
	}
	f, e := os.CreateTemp(tmp, "relay-folder-*.zip")
	if e != nil {
		return e
	}
	defer os.Remove(f.Name())
	e = packFolder(ctx, src, f)
	closeErr := f.Close()
	if e != nil {
		return e
	}
	if closeErr != nil {
		return closeErr
	}
	return share(ctx, f.Name(), ip, ready)
}
