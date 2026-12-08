package board

import (
	"errors"
	"io/fs"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"time"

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

// ReadThings reads `things` from a tree, in its order; a missing file is none.
func ReadThings(tree string) ([]Thing, error) {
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

// ReadReservations reads the reservations of a thing (every thing when thing is ""), in the order of their ids.
func ReadReservations(tree, thing string) ([]Reservation, error) {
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

// readDir reads every record of a folder of the tree, by file name.
func readDir(tree, dir string) (map[string]map[string]string, error) {
	out := map[string]map[string]string{}
	entries, err := os.ReadDir(filepath.Join(tree, dir))
	if errors.Is(err, fs.ErrNotExist) {
		return out, nil
	}
	if err != nil {
		return nil, exit.New(exit.Failed, "cannot read %s: %v", dir, err)
	}
	for _, e := range entries {
		if e.IsDir() || !NameRE.MatchString(e.Name()) {
			continue
		}
		m, err := kv.Load(filepath.Join(tree, dir, e.Name()))
		if err != nil {
			return nil, exit.New(exit.Failed, "cannot read %s/%s: %v", dir, e.Name(), err)
		}
		out[e.Name()] = m
	}
	return out, nil
}

// Snapshot is the whole board as read once by a command: what the board, --json and the reasons print from.
type Snapshot struct {
	Now, AsOf    time.Time
	Stale        bool
	Primary      string
	Host         string
	Things       []Thing
	Claims       map[string]map[string]string // by thing
	Lanes        map[string]map[string]string // by lane
	Reservations []Reservation
	Limits       map[string]string
	Beats        map[string]Beat // by host
}

// Alive is a lane's liveness as another host sees it (format.md, "The beat"): "" with no session; "yes" when its
// host's beat is fresh and names it; "lost" when the beat is fresh, newer than the lane's since=, and does not name
// it (written lost only by that host); "silent" when the beat is not fresh or there is none.
func (s *Snapshot) Alive(lane string) string {
	rec := s.Lanes[lane]
	if rec == nil || rec["session"] == "" {
		return ""
	}
	bt, ok := s.Beats[rec["host"]]
	if !ok || !bt.Fresh(s.Now) {
		return "silent"
	}
	if bt.Names(lane) {
		return "yes"
	}
	if since, err := time.Parse(time.RFC3339, rec["since"]); err == nil && !bt.Time.After(since) {
		return "yes" // the beat is older than what the lane last did: not yet looked at
	}
	return "lost"
}

// LaneNames is the lanes' names, sorted.
func (s *Snapshot) LaneNames() []string {
	var names []string
	for n := range s.Lanes {
		names = append(names, n)
	}
	sort.Strings(names)
	return names
}

// Holds is the things a lane holds, in the order of `things`.
func (s *Snapshot) Holds(lane string) []string {
	var out []string
	for _, t := range s.Things {
		if c, ok := s.Claims[t.Name]; ok && c["lane"] == lane {
			out = append(out, t.Name)
		}
	}
	return out
}

// Snapshot reads the clone as it is now (after Read); stale and asOf are Read's.
func (b *Board) Snapshot(stale bool, asOf time.Time) (*Snapshot, error) {
	now, err := Now()
	if err != nil {
		return nil, err
	}
	s := &Snapshot{Now: now, AsOf: asOf, Stale: stale, Primary: b.Primary(), Host: b.Host}
	if s.Things, err = ReadThings(b.Dir); err != nil {
		return nil, err
	}
	if s.Claims, err = readDir(b.Dir, "claims"); err != nil {
		return nil, err
	}
	if s.Lanes, err = readDir(b.Dir, "lanes"); err != nil {
		return nil, err
	}
	if s.Reservations, err = ReadReservations(b.Dir, ""); err != nil {
		return nil, err
	}
	if s.Limits, _, err = kv.LoadOrEmpty(filepath.Join(b.Dir, "limits")); err != nil {
		return nil, exit.New(exit.Failed, "cannot read limits: %v", err)
	}
	s.Beats = b.Beats()
	if !stale {
		s.AsOf = now
	}
	return s, nil
}
