package main

import (
	"bufio"
	"context"
	"database/sql"
	_ "embed"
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

const brand = "LanMend"

//go:embed VERSION
var versionText string

const usage = "usage: lanmend send FILE [IP] | send-folder DIR [IP] | receive/resume/receive-compact/resume-updated/trial-pause DEST < invitation | plan-salvage DEST [--from OLD] SEED... | salvage DEST SHA256 MAX_BYTES [--from OLD] SEED... | plan-salvage-fine DEST [--from OLD] SEED... | salvage-fine DEST SHA256 MAX_BYTES [--from OLD] SEED... | plan-repair OLD NEW | repair OLD NEW SHA256 MAX_BYTES | plan-from OLD NEW | resume-from OLD NEW MAX_MiB < invitation | check-offline/finish-offline DEST [LOCAL_FILE] | pause/cancel DEST | list | verify FILE | discover | doctor/benchmark --json [WORKDIR] | field-send IP SENDER.json | field-receive RECEIVER.json [OLD_PARENT NEW_PARENT] | --version | --help"

const trialDigest = "47b7e72e1dcc958d4c92fc644c7518abe064b2c468a140a01af688792f44eda5"

var errTrialSource = errors.New("trial pause requires the 256 MiB guide sample")
var errTrialPaused = errors.New("trial paused at 128 MiB")

func localAddresses() []string {
	var options []string
	ips, _ := net.InterfaceAddrs()
	for _, i := range ips {
		if n, ok := i.(*net.IPNet); ok && n.IP.To4() != nil && n.IP.IsPrivate() {
			options = append(options, n.IP.String())
		}
	}
	return append(options, "127.0.0.1")
}
func listenIP() string {
	return localAddresses()[0]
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
	if _, e = db.Exec(compactSchema); e != nil {
		db.Close()
		return nil, e
	}
	if _, e = db.Exec(offlineSchema); e != nil {
		db.Close()
		return nil, e
	}
	return db, nil
}
func transfer(ctx context.Context, code, path string, progress func(int64, int64)) (Receipt, error) {
	return transferMode(ctx, code, path, progress, false)
}
func transferMode(ctx context.Context, code, path string, progress func(int64, int64), trial bool) (Receipt, error) {
	return transferWith(ctx, code, path, progress, receiveOptions{trial: trial})
}
func transferWith(ctx context.Context, code, path string, progress func(int64, int64), opts receiveOptions) (Receipt, error) {
	path, e := filepath.Abs(path)
	if e != nil {
		return Receipt{}, e
	}
	if opts.from != "" {
		if opts.trial || opts.previous || opts.review == nil {
			return Receipt{}, errors.New("incompatible receive modes")
		}
		opts.from, e = filepath.Abs(opts.from)
		if e != nil {
			return Receipt{}, e
		}
		if opts.from == path {
			return Receipt{}, errSameDestination
		}
		// Nonblocking OS locks let simultaneous A→B and B→A attempts fail fast.
		oldLock, err := lockJob(opts.from)
		if err != nil {
			return Receipt{}, err
		}
		defer oldLock.Close()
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
	started := false
	begin := func() error {
		_, err := db.Exec("INSERT OR REPLACE INTO jobs VALUES(?, 'receiving',0,0)", path)
		started = err == nil
		return err
	}
	if opts.from != "" || opts.seeds != nil {
		if opts.review == nil || opts.previous || opts.trial {
			return Receipt{}, errSeeds
		}
		review := opts.review
		opts.review = func(c context.Context, q Receipt) error {
			if err := review(c, q); err != nil {
				return err
			}
			if err := c.Err(); err != nil {
				return err
			}
			return begin()
		}
	} else if err := begin(); err != nil {
		return Receipt{}, err
	}
	ctx, cancel := context.WithCancel(ctx)
	defer cancel()
	var state string
	r, e := receiveWith(ctx, code, path, func(d, t int64) {
		if err := db.QueryRow("UPDATE jobs SET done=?,total=? WHERE path=? RETURNING state", d, t, path).Scan(&state); err != nil || state != "receiving" {
			cancel()
		}
		progress(d, t)
	}, opts)
	if !started {
		return r, e
	}
	if e == nil {
		state = "verified"
	} else if state != "cancelled" {
		state = "paused"
	}
	_, err := db.Exec("UPDATE jobs SET state=? WHERE path=?", state, path)
	if err != nil {
		return r, errors.Join(e, err)
	}
	return r, e
}
func cli(args []string) error {
	if len(args) == 1 {
		switch args[0] {
		case "--version":
			fmt.Println(brand, strings.TrimSpace(versionText))
			return nil
		case "--help", "-h":
			fmt.Println(brand)
			fmt.Println(usage)
			return nil
		}
	}
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	if args[0] == "field-send" || args[0] == "field-receive" {
		return fieldCommand(ctx, args, os.Stdin, os.Stdout)
	}
	if args[0] == "doctor" || args[0] == "benchmark" {
		return diagnostics(ctx, args, os.Stdout)
	}
	if args[0] == "check-offline" || args[0] == "finish-offline" {
		return offlineCommand(ctx, args, os.Stdout)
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
		return errors.New(usage)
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
	case "plan-salvage", "salvage", "plan-salvage-fine", "salvage-fine", "plan-repair", "repair":
		return salvageCommand(ctx, args, os.Stdin, os.Stdout)
	case "plan-from", "resume-from":
		printReceipt := func(q Receipt) error { return json.NewEncoder(os.Stdout).Encode(q) }
		opts, err := moveReview(args, printReceipt)
		if err != nil {
			return err
		}
		code, _ := bufio.NewReader(os.Stdin).ReadString('\n')
		r, err := transferWith(ctx, code, args[2], func(d, t int64) { fmt.Fprintln(os.Stderr, d, t) }, opts)
		if errors.Is(err, errPlanOnly) {
			return nil
		}
		if err != nil {
			return err
		}
		return printReceipt(r)
	case "receive", "receive-compact", "resume", "trial-pause", "resume-updated":
		if args[0] == "receive-compact" && (len(args) != 2 || args[1] == "") {
			return errors.New(usage)
		}
		code, _ := bufio.NewReader(os.Stdin).ReadString('\n')
		trial := args[0] == "trial-pause"
		r, e := transferWith(ctx, code, args[1], func(d, t int64) { fmt.Fprintln(os.Stderr, d, t) }, receiveOptions{compact: args[0] == "receive-compact", trial: trial, previous: args[0] == "resume-updated"})
		if trial && e == errTrialPaused {
			return json.NewEncoder(os.Stdout).Encode(map[string]any{"state": "paused", "bytes": r.Reused + r.Received})
		}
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
