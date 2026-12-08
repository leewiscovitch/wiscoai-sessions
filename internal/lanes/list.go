package lanes

import (
	"fmt"
	"io"

	"github.com/leewiscovitch/wiscoai-sessions/internal/board"
	"github.com/leewiscovitch/wiscoai-sessions/internal/exit"
)

// ListCmd is `lanex list` (commands.md): one line per thing in the order of `things`, the names padded to the
// longest: "<thing>  <lane>  <since>  <for or ->", or "<thing>  free". With the primary out of reach, the local
// copy, its first line saying so.
func ListCmd(args []string, stdout io.Writer) error {
	if len(args) > 0 {
		return exit.New(exit.Usage, "usage: lanex list")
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
	stale, asOf, err := b.Read()
	if err != nil {
		return err
	}
	if stale {
		fmt.Fprintln(stdout, board.StaleLine(asOf))
	}
	things, err := Things(b.Dir)
	if err != nil {
		return err
	}
	w := 0
	for _, t := range things {
		w = max(w, len(t.Name))
	}
	for _, t := range things {
		c, held, err := Claim(b.Dir, t.Name)
		if err != nil {
			return err
		}
		if held {
			line := fmt.Sprintf("%-*s  %s  %s  %s", w, t.Name, c["lane"], c["since"], orDash(c["for"]))
			if c["lender"] != "" {
				line += fmt.Sprintf("  (lent by %s)", c["lender"])
			}
			fmt.Fprintln(stdout, line)
			continue
		}
		line := fmt.Sprintf("%-*s  free", w, t.Name)
		rs, err := Reservations(b.Dir, t.Name)
		if err != nil {
			return err
		}
		for _, r := range rs {
			if !r.Ended(now) {
				line += fmt.Sprintf("  (reserved for %s from %s)", r.For, stampOrDash(r.From))
				break
			}
		}
		fmt.Fprintln(stdout, line)
	}
	return nil
}
