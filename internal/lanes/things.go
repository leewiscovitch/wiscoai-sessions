// Package lanes is the commands on the board's things, claims and lanes (commands.md, the nine old commands and
// what grows from them), each a step for board.Write or a read of the clone.
package lanes

import (
	"errors"
	"io/fs"
	"os"
	"path/filepath"
	"strings"
	"time"

	"github.com/leewiscovitch/wiscoai-sessions/internal/board"
	"github.com/leewiscovitch/wiscoai-sessions/internal/exit"
	"github.com/leewiscovitch/wiscoai-sessions/internal/kv"
)

// Thing is a line of `things`: a name and its pools.
type Thing struct {
	Name  string
	Pools []string
}

// InPool: the thing is in the pool.
func (t Thing) InPool(p string) bool {
	for _, q := range t.Pools {
		if q == p {
			return true
		}
	}
	return false
}

// Things reads `things` from the tree, in its order; a missing file is none.
func Things(tree string) ([]Thing, error) {
	data, err := os.ReadFile(filepath.Join(tree, "things"))
	if errors.Is(err, fs.ErrNotExist) {
		return nil, nil
	}
	if err != nil {
		return nil, exit.New(exit.Failed, "cannot read things: %v", err)
	}
	var ts []Thing
	for _, line := range strings.Split(string(data), "\n") {
		f := strings.Fields(line)
		if len(f) == 0 {
			continue
		}
		ts = append(ts, Thing{Name: f[0], Pools: f[1:]})
	}
	return ts, nil
}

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

// Reservation is a file of reservations/: a thing kept for a lane or the owner over a window.
type Reservation struct {
	ID, Thing, For, Why string
	From, Until         time.Time // zero: at once; until unreserve
}

// Ended: the window is over at now.
func (r Reservation) Ended(now time.Time) bool { return !r.Until.IsZero() && !now.Before(r.Until) }

// Running: the window holds now.
func (r Reservation) Running(now time.Time) bool {
	return !r.Ended(now) && (r.From.IsZero() || !now.Before(r.From))
}

// Reservations reads the reservations of a thing (all things when thing is empty), in the order of their ids.
func Reservations(tree, thing string) ([]Reservation, error) {
	entries, err := os.ReadDir(filepath.Join(tree, "reservations"))
	if errors.Is(err, fs.ErrNotExist) {
		return nil, nil
	}
	if err != nil {
		return nil, exit.New(exit.Failed, "cannot read reservations: %v", err)
	}
	var rs []Reservation
	for _, e := range entries {
		m, err := kv.Load(filepath.Join(tree, "reservations", e.Name()))
		if err != nil {
			return nil, exit.New(exit.Failed, "cannot read reservations/%s: %v", e.Name(), err)
		}
		if thing != "" && m["thing"] != thing {
			continue
		}
		r := Reservation{ID: e.Name(), Thing: m["thing"], For: m["for"], Why: m["why"]}
		r.From, _ = time.Parse(time.RFC3339, m["from"])
		r.Until, _ = time.Parse(time.RFC3339, m["until"])
		rs = append(rs, r)
	}
	return rs, nil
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
