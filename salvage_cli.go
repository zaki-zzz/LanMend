package main

import (
	"bufio"
	"context"
	"encoding/hex"
	"encoding/json"
	"errors"
	"io"
	"strconv"
)

func salvageCommand(ctx context.Context, args []string, in io.Reader, out io.Writer) error {
	const help = "usage: lanmend plan-salvage[-fine] DEST [--from OLD] SEED... | salvage[-fine] DEST SHA256 MAX_BYTES [--from OLD] SEED... | plan-repair OLD NEW | repair OLD NEW SHA256 MAX_BYTES"
	if len(args) < 3 || args[1] == "" {
		return errors.New(help)
	}
	repair := args[0] == "plan-repair" || args[0] == "repair"
	preview := args[0] == "plan-salvage" || args[0] == "plan-salvage-fine" || args[0] == "plan-repair"
	fine := args[0] == "plan-salvage-fine" || args[0] == "salvage-fine"
	opts := receiveOptions{}
	dest := args[1]
	tail := args[2:]
	if repair {
		if args[2] == "" || (preview && len(args) != 3) || (!preview && len(args) != 5) {
			return errors.New(help)
		}
		opts.from, dest, tail = args[1], args[2], args[3:]
	}
	var expected string
	var budget int64
	if !preview {
		if !repair && len(tail) < 3 {
			return errors.New(help)
		}
		raw, err := hex.DecodeString(tail[0])
		n, e := strconv.ParseUint(tail[1], 10, 64)
		if err != nil || len(raw) != 32 || e != nil || n > 1<<38 {
			return errors.New(help)
		}
		expected = hex.EncodeToString(raw)
		budget = int64(n)
		tail = tail[2:]
	}
	if !repair && tail[0] == "--from" {
		if len(tail) < 3 || tail[1] == "" {
			return errors.New(help)
		}
		opts.from = tail[1]
		tail = tail[2:]
	}
	if len(tail) > maxSeeds {
		return errSeeds
	}
	opts.seeds = &seedSelection{paths: tail, fine: fine, repair: repair}
	print := json.NewEncoder(out).Encode
	opts.review = func(_ context.Context, q Receipt) error {
		if preview {
			var view any = opts.seeds.quote
			if repair {
				view = struct {
					seedQuote
					Recovered int64
				}{opts.seeds.quote, q.Reused - opts.seeds.quote.Checkpoint}
			}
			if err := print(view); err != nil {
				return err
			}
			return errPlanOnly
		}
		if expected != q.Sum || q.Received > budget {
			return errBudget
		}
		return nil
	}
	code, err := bufio.NewReader(io.LimitReader(in, 4096)).ReadString('\n')
	if err != nil && err != io.EOF {
		return err
	}
	r, err := transferWith(ctx, code, dest, func(int64, int64) {}, opts)
	if errors.Is(err, errPlanOnly) {
		return nil
	}
	if err != nil {
		return err
	}
	return print(r)
}
