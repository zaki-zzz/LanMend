package main

import (
	"bufio"
	"context"
	"database/sql"
	"encoding/json"
	"errors"
	"fmt"
	"github.com/grandcat/zeroconf"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"strings"
)

func listenIP() string {
	ips, _ := net.InterfaceAddrs()
	for _, i := range ips {
		if n, ok := i.(*net.IPNet); ok && n.IP.To4() != nil && n.IP.IsPrivate() {
			return n.IP.String()
		}
	}
	return "127.0.0.1"
}
func share(ctx context.Context, path, ip string, ready func(string)) error {
	ctx, cancel := context.WithCancel(ctx)
	defer cancel()
	if addr := net.ParseIP(ip); addr.To4() == nil || (!addr.IsPrivate() && !addr.IsLoopback()) {
		return errors.New("select a local IPv4 address")
	}
	return offer(ctx, path, net.JoinHostPort(ip, "0"), func(code string) {
		ready(code)
		if !net.ParseIP(ip).IsLoopback() {
			s, e := zeroconf.Register("Relay-"+strings.Split(code, "#")[1][:8], "_relayfile._tcp", "local.", portOf(code), []string{"v=1"}, nil)
			if e == nil {
				go func() { <-ctx.Done(); s.Shutdown() }()
			}
		}
	})
}
func portOf(code string) int {
	_, p, _ := net.SplitHostPort(strings.Split(code, "#")[0])
	var n int
	fmt.Sscan(p, &n)
	return n
}
func discover() error {
	entries, e := nearby(context.Background())
	if e != nil {
		return e
	}
	for _, addr := range entries {
		fmt.Println(addr)
	}
	return nil
}

type configKey struct{}

func ledger() (*sql.DB, error) {
	dir, e := os.UserConfigDir()
	if e != nil {
		return nil, e
	}
	return ledgerAt(filepath.Join(dir, "RelayLab"))
}
func ledgerAt(dir string) (*sql.DB, error) {
	var e error
	if e = os.MkdirAll(dir, 0700); e != nil {
		return nil, e
	}
	db, e := sql.Open("sqlite3", filepath.Join(dir, "tasks.db")+"?_busy_timeout=5000")
	if e != nil {
		return nil, e
	}
	_, e = db.Exec("CREATE TABLE IF NOT EXISTS jobs (path TEXT PRIMARY KEY,state TEXT,done INTEGER,total INTEGER)")
	if e != nil {
		db.Close()
		return nil, e
	}
	return db, nil
}
func transfer(ctx context.Context, code, path string, progress func(int64, int64)) (Receipt, error) {
	path, e := filepath.Abs(path)
	if e != nil {
		return Receipt{}, e
	}
	lock, e := lockJob(path)
	if e != nil {
		return Receipt{}, e
	}
	defer lock.Close()
	db, e := ledger()
	if e != nil {
		return Receipt{}, e
	}
	defer db.Close()
	_, e = db.Exec("INSERT OR REPLACE INTO jobs VALUES(?, 'receiving',0,0)", path)
	if e != nil {
		return Receipt{}, e
	}
	ctx, cancel := context.WithCancel(ctx)
	defer cancel()
	var state string
	r, e := receive(ctx, code, path, func(d, t int64) {
		if err := db.QueryRow("UPDATE jobs SET done=?,total=? WHERE path=? RETURNING state", d, t, path).Scan(&state); err != nil || state != "receiving" {
			cancel()
		}
		progress(d, t)
	})
	if e == nil {
		state = "verified"
	} else if state != "cancelled" {
		state = "paused"
	}
	_, err := db.Exec("UPDATE jobs SET state=? WHERE path=?", state, path)
	return r, errors.Join(e, err)
}
func cli(args []string) error {
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	if args[0] == "doctor" || args[0] == "benchmark" {
		return diagnostics(ctx, args, os.Stdout)
	}
	if args[0] == "discover" {
		return discover()
	}
	if args[0] == "list" {
		db, e := ledger()
		if e != nil {
			return e
		}
		defer db.Close()
		rows, e := db.Query("SELECT * FROM jobs")
		if e != nil {
			return e
		}
		defer rows.Close()
		for rows.Next() {
			var path, state string
			var d, t int64
			if e = rows.Scan(&path, &state, &d, &t); e != nil {
				return e
			}
			json.NewEncoder(os.Stdout).Encode(map[string]any{"path": path, "state": state, "bytes": d, "total": t})
		}
		return rows.Err()
	}
	if len(args) < 2 {
		return errors.New("usage: relay send FILE [IP] | send-folder DIR [IP] | receive/resume DEST < invitation | pause/cancel DEST | list | verify FILE | discover | doctor/benchmark --json [WORKDIR]")
	}
	switch args[0] {
	case "send", "send-folder":
		ip := listenIP()
		if len(args) > 2 {
			ip = args[2]
		}
		send := share
		if args[0] == "send-folder" {
			send = shareFolder
		}
		e := send(ctx, args[1], ip, func(code string) { fmt.Println(code) })
		if errors.Is(e, http.ErrServerClosed) {
			return nil
		}
		return e
	case "receive", "resume":
		code, _ := bufio.NewReader(os.Stdin).ReadString('\n')
		r, e := transfer(ctx, code, args[1], func(d, t int64) { fmt.Fprintln(os.Stderr, d, t) })
		json.NewEncoder(os.Stdout).Encode(r)
		return e
	case "verify":
		f, e := regular(args[1])
		if e != nil {
			return e
		}
		defer f.Close()
		m, e := scan(f)
		if e == nil {
			fmt.Println(m.Sum)
		}
		return e
	case "pause", "cancel":
		db, e := ledger()
		if e != nil {
			return e
		}
		defer db.Close()
		p, e := filepath.Abs(args[1])
		if e != nil {
			return e
		}
		state := "paused"
		if args[0] == "cancel" {
			state = "cancelled"
		}
		_, e = db.Exec("UPDATE jobs SET state=? WHERE path=? AND state='receiving'", state, p)
		return e
	}
	return errors.New("unknown command")
}
func main() {
	if len(os.Args) == 1 {
		desktop()
		return
	}
	if e := cli(os.Args[1:]); e != nil {
		fmt.Fprintln(os.Stderr, e)
		os.Exit(1)
	}
}
