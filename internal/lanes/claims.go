package lanes

import (
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strings"
	"time"

	"github.com/leewiscovitch/wiscoai-sessions/internal/board"
	"github.com/leewiscovitch/wiscoai-sessions/internal/exit"
	"github.com/leewiscovitch/wiscoai-sessions/internal/kv"
)

const claimUsage = `usage: lanex claim <thing> | --any <pool> [--lane <lane>] [--for "<text>"]`

// ClaimCmd is `lanex claim <thing>|--any <pool> [--lane <lane>] [--for "<text>"]` (commands.md). The claim's
// condition, "the file does not exist", is checked inside the write step against the primary's newest board, and
// the push is the one atomic moment: two hosts never both get a thing, and the one that lost is told who has it.
func ClaimCmd(args []string, stdout io.Writer) error {
	var thing, pool, lane, text string
	for i := 0; i < len(args); i++ {
		a := args[i]
		switch a {
		case "--lane", "--for", "--any":
			if i+1 >= len(args) {
				return exit.New(exit.Usage, "%s", map[string]string{
					"--lane": "--lane needs a name", "--for": "--for needs a text", "--any": "--any needs a pool"}[a])
			}
			i++
			switch a {
			case "--lane":
				lane = args[i]
			case "--for":
				text = kv.Clean(args[i])
			case "--any":
				pool = args[i]
			}
		default:
			if strings.HasPrefix(a, "-") {
				return exit.New(exit.Usage, "unknown option %s", a)
			}
			if thing != "" {
				return exit.New(exit.Usage, "one thing at a time")
			}
			thing = a
		}
	}
	if pool != "" {
		if thing != "" {
			return exit.New(exit.Usage, "a thing or --any <pool>, not both")
		}
		if !board.NameRE.MatchString(pool) {
			return exit.New(exit.Usage, "bad pool name '%s'", pool)
		}
	} else {
		if thing == "" {
			return exit.New(exit.Usage, "%s", claimUsage)
		}
		if !board.NameRE.MatchString(thing) {
			return exit.New(exit.Usage, "bad thing name '%s'", thing)
		}
	}
	lane, err := ResolveGiven(lane)
	if err != nil {
		return err
	}
	now, err := board.Now()
	if err != nil {
		return err
	}
	b, err := board.Open(board.HomeDir())
	if err != nil {
		return err
	}
	defer b.Close()
	b.Author = lane
	var got, warn string
	err = b.WriteAs(func(tree string) (string, error) {
		got, warn = "", ""
		things, err := Things(tree)
		if err != nil {
			return "", err
		}
		claim := map[string]string{"lane": lane, "for": text, "since": board.Stamp(now), "host": b.Host}
		if pool != "" {
			inPool := false
			for _, t := range things {
				if !t.InPool(pool) {
					continue
				}
				inPool = true
				if _, held, err := Claim(tree, t.Name); err != nil || held {
					if err != nil {
						return "", err
					}
					continue
				}
				rs, err := Reservations(tree, t.Name)
				if err != nil {
					return "", err
				}
				if reservedForOther(rs, lane, now) {
					continue
				}
				got = t.Name
				break
			}
			if !inPool {
				return "", exit.New(exit.Usage, "unknown pool '%s'", pool)
			}
			if got == "" {
				return "", &exit.Error{Code: exit.Refused, Msg: "no free thing in pool " + pool}
			}
		} else {
			known := false
			for _, t := range things {
				if t.Name == thing {
					known = true
				}
			}
			if !known {
				return "", exit.New(exit.Usage, "unknown thing '%s'", thing)
			}
			if c, held, err := Claim(tree, thing); err != nil {
				return "", err
			} else if held {
				return "", &exit.Error{Code: exit.Refused, Stdout: holderLine(thing, c)}
			}
			rs, err := Reservations(tree, thing)
			if err != nil {
				return "", err
			}
			for _, r := range rs {
				if r.For == lane || r.Ended(now) {
					continue
				}
				if r.Running(now) {
					return "", &exit.Error{Code: exit.Refused, Stdout: fmt.Sprintf("%s is reserved for %s until %s (%s)",
						thing, r.For, stampOrDash(r.Until), r.ID)}
				}
				warn = fmt.Sprintf("%s is reserved for %s from %s", thing, r.For, board.Stamp(r.From))
			}
			got = thing
		}
		if err := kv.Save(filepath.Join(tree, "claims", got), ClaimKeys, claim); err != nil {
			return "", exit.New(exit.Failed, "cannot write claims/%s: %v", got, err)
		}
		return "claim " + lane + " " + got, nil
	})
	if err != nil {
		return err
	}
	if warn != "" {
		fmt.Fprintln(os.Stderr, "lanex: "+warn)
	}
	if pool != "" {
		fmt.Fprintln(stdout, got)
	}
	return nil
}

// reservedForOther: a reservation of the thing for another that has not ended (claim --any leaves the thing).
func reservedForOther(rs []Reservation, lane string, now time.Time) bool {
	for _, r := range rs {
		if r.For != lane && !r.Ended(now) {
			return true
		}
	}
	return false
}

// holderLine is the refused claim's line: "<thing> is held by <lane> since <since> for <for or ->".
func holderLine(thing string, c map[string]string) string {
	return fmt.Sprintf("%s is held by %s since %s for %s", thing, c["lane"], c["since"], orDash(c["for"]))
}
