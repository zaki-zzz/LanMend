package main

import (
	"context"
	"fmt"
	"net"
	"sort"
	"time"

	"github.com/grandcat/zeroconf"
)

type jobRecord struct {
	Path        string
	State       string
	Done, Total int64
	Compact     bool
}

func history() ([]jobRecord, error) {
	db, e := ledger()
	if e != nil {
		return nil, e
	}
	defer db.Close()
	rows, e := db.Query("SELECT path,state,done,total,EXISTS(SELECT 1 FROM compact WHERE compact.path=jobs.path) FROM jobs ORDER BY rowid DESC LIMIT 50")
	if e != nil {
		return nil, e
	}
	defer rows.Close()
	var items []jobRecord
	for rows.Next() {
		var job jobRecord
		if e = rows.Scan(&job.Path, &job.State, &job.Done, &job.Total, &job.Compact); e != nil {
			return nil, e
		}
		if job.State == "receiving" {
			if lock, err := lockJob(job.Path); err == nil {
				lock.Close()
				job.State = "interrupted"
			}
		}
		items = append(items, job)
	}
	return items, rows.Err()
}

func nearby(parent context.Context) ([]string, error) {
	r, e := zeroconf.NewResolver(nil)
	if e != nil {
		return nil, e
	}
	ctx, cancel := context.WithTimeout(parent, 4*time.Second)
	defer cancel()
	entries := make(chan *zeroconf.ServiceEntry, 16)
	if e = r.Browse(ctx, "_relayfile._tcp", "local.", entries); e != nil {
		return nil, e
	}
	seen := map[string]bool{}
	result := []string{}
	for {
		select {
		case <-ctx.Done():
			sort.Strings(result)
			return result, nil
		case entry, ok := <-entries:
			if !ok {
				sort.Strings(result)
				return result, nil
			}
			if entry == nil || entry.Port < 1 || entry.Port > 65535 {
				continue
			}
			for _, a := range entry.AddrIPv4 {
				if a.To4() == nil || !net.IP(a).IsPrivate() {
					continue
				}
				addr := fmt.Sprintf("%s:%d", a, entry.Port)
				if !seen[addr] && len(result) < 32 {
					seen[addr] = true
					result = append(result, addr)
				}
			}
		}
	}
}
