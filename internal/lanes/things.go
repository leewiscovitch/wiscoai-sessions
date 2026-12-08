// Package lanes is the commands on the board's things, claims and lanes (commands.md, the nine old commands and
// what grows from them), each a step for board.Write or a read of the clone.
package lanes

import (
	"path/filepath"
	"time"

	"github.com/leewiscovitch/wiscoai-sessions/internal/board"
	"github.com/leewiscovitch/wiscoai-sessions/internal/exit"
	"github.com/leewiscovitch/wiscoai-sessions/internal/kv"
)

// Thing is a line of `things` (board.Thing).
type Thing = board.Thing

// Things reads `things` from the tree, in its order.
func Things(tree string) ([]Thing, error) { return board.ReadThings(tree) }

// ClaimKeys is the order of a claim's keys (format.md).
var ClaimKeys = []string{"lane", "for", "since", "host", "lender", "until"}

// Claim reads claims/<thing>; ok false when the thing is free.
func Claim(tree, thing string) (map[string]string, bool, error) {
	m, ok, err := kv.LoadOrEmpty(filepath.Join(tree, "claims", thing))
	if err != nil {
		return nil, false, exit.New(exit.Failed, "cannot read claims/%s: %v", thing, err)
	}
	return m, ok, nil
}

// Reservation is a file of reservations/ (board.Reservation).
type Reservation = board.Reservation

// Reservations reads the reservations of a thing (all when thing is ""), in the order of their ids.
func Reservations(tree, thing string) ([]Reservation, error) {
	return board.ReadReservations(tree, thing)
}

// orDash is the text, or "-" when it is empty.
func orDash(s string) string {
	if s == "" {
		return "-"
	}
	return s
}

func stampOrDash(t time.Time) string {
	if t.IsZero() {
		return "-"
	}
	return board.Stamp(t)
}
