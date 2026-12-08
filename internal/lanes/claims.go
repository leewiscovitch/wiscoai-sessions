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
	if lane != "" && !board.NameRE.MatchString(lane) {
		return exit.New(exit.Usage, "bad lane name '%s'", lane)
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
	lane, err = Resolve(b, lane)
	if err != nil {
		return err
	}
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

// ReleaseCmd is `lanex release <thing>` (commands.md): frees a claim, from any lane; a lent thing goes back to its
// lender instead.
func ReleaseCmd(args []string, stdout io.Writer) error {
	if len(args) != 1 {
		return exit.New(exit.Usage, "usage: lanex release <thing>")
	}
	thing := args[0]
	if !board.NameRE.MatchString(thing) {
		return exit.New(exit.Usage, "bad thing name '%s'", thing)
	}
	b, err := openBoard()
	if err != nil {
		return err
	}
	defer b.Close()
	b.Author = callerOrDash(b)
	at := now()
	return b.WriteAs(func(tree string) (string, error) {
		things, err := Things(tree)
		if err != nil {
			return "", err
		}
		if !hasThing(things, thing) {
			return "", exit.New(exit.Usage, "unknown thing '%s'", thing)
		}
		c, held, err := Claim(tree, thing)
		if err != nil {
			return "", err
		}
		if !held {
			return "", &exit.Error{Code: exit.Refused, Msg: thing + " was not held"}
		}
		f := filepath.Join(tree, "claims", thing)
		if lender := c["lender"]; lender != "" {
			back := map[string]string{"lane": lender, "for": c["for"], "since": at, "host": b.Host}
			if err := kv.Save(f, ClaimKeys, back); err != nil {
				return "", exit.New(exit.Failed, "cannot write claims/%s: %v", thing, err)
			}
			return "return " + c["lane"] + " " + thing, nil
		}
		if err := os.Remove(f); err != nil {
			return "", exit.New(exit.Failed, "cannot remove claims/%s: %v", thing, err)
		}
		return "release " + c["lane"] + " " + thing, nil
	})
}

// callerOrDash is the calling lane when one is found (given by $LANEX_LANE or the folder), else "-".
func callerOrDash(b *board.Board) string {
	if l, err := Resolve(b, ""); err == nil {
		return l
	}
	return "-"
}

func hasThing(things []Thing, name string) bool {
	for _, t := range things {
		if t.Name == name {
			return true
		}
	}
	return false
}

// ThingCmd is `lanex thing add <thing> [<pool>...]` and `lanex thing rm <thing>` (commands.md).
func ThingCmd(args []string, stdout io.Writer) error {
	const usage = "usage: lanex thing add <thing> [<pool>...] | lanex thing rm <thing>"
	if len(args) < 2 || (args[0] != "add" && args[0] != "rm") || (args[0] == "rm" && len(args) != 2) {
		return exit.New(exit.Usage, usage)
	}
	thing := args[1]
	if !board.NameRE.MatchString(thing) {
		return exit.New(exit.Usage, "bad thing name '%s'", thing)
	}
	pools := args[2:]
	for _, p := range pools {
		if !board.NameRE.MatchString(p) {
			return exit.New(exit.Usage, "bad pool name '%s'", p)
		}
	}
	b, err := openBoard()
	if err != nil {
		return err
	}
	defer b.Close()
	b.Author = callerOrDash(b)
	t0, _ := board.Now()
	return b.Write("thing-"+args[0]+" - "+thing, func(tree string) error {
		things, err := Things(tree)
		if err != nil {
			return err
		}
		var out []Thing
		found := false
		for _, t := range things {
			if t.Name != thing {
				out = append(out, t)
				continue
			}
			found = true
			if args[0] == "add" {
				out = append(out, Thing{Name: thing, Pools: pools})
			}
		}
		if args[0] == "add" && !found {
			out = append(out, Thing{Name: thing, Pools: pools})
		}
		if args[0] == "rm" {
			if !found {
				return exit.New(exit.Usage, "unknown thing '%s'", thing)
			}
			if c, held, err := Claim(tree, thing); err != nil {
				return err
			} else if held {
				return &exit.Error{Code: exit.Refused, Msg: thing + " is held by " + c["lane"]}
			}
			rs, err := Reservations(tree, thing)
			if err != nil {
				return err
			}
			for _, r := range rs {
				if !r.Ended(t0) {
					return &exit.Error{Code: exit.Refused, Msg: fmt.Sprintf("%s is reserved (%s)", thing, r.ID)}
				}
			}
		}
		var sb strings.Builder
		for _, t := range out {
			sb.WriteString(strings.Join(append([]string{t.Name}, t.Pools...), " "))
			sb.WriteByte('\n')
		}
		if err := os.WriteFile(filepath.Join(tree, "things"), []byte(sb.String()), 0o644); err != nil {
			return exit.New(exit.Failed, "cannot write things: %v", err)
		}
		return nil
	})
}
