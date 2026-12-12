// Package queue is what a queued lane waits for: its reason (commands.md, "The board"), worked out when it is
// shown and never stored. Task 4 builds the reasons the board needs; slots, budgets and plan tasks come with the
// queue's own tasks.
package queue

import (
	"fmt"
	"os"
	"strings"
	"time"

	"github.com/leewiscovitch/wiscoai-sessions/internal/board"
)

// Reason is a queued lane's reason, the first that holds: held; after <x>; needs <thing>: held by <lane>; needs
// <thing>: reserved for <x> from <HH:MM>; ready; for a lane that needs owner, ready (the owner starts it). Any
// other lane: "".
func Reason(s *board.Snapshot, lane string) string {
	rec, ok := s.Lanes[lane]
	if !ok || rec["state"] != "queued" {
		return ""
	}
	if rec["hold"] == "1" {
		return "held"
	}
	for _, x := range List(rec["after"], ",") {
		if waitsFor(s, x) {
			return "after " + x
		}
	}
	needsOwner := false
	for _, n := range List(rec["needs"], ",") {
		if n == "nothing" {
			continue
		}
		if pool, ok := strings.CutPrefix(n, "any "); ok {
			if why := poolBusy(s, lane, strings.TrimSpace(pool)); why != "" {
				return why
			}
			continue
		}
		if n == "owner" {
			needsOwner = true
		}
		if c, held := s.Claims[n]; held && c["lane"] != lane {
			return fmt.Sprintf("needs %s: held by %s", n, c["lane"])
		}
		if r, ok := reservedFor(s, n, lane); ok {
			return fmt.Sprintf("needs %s: reserved for %s from %s", n, r.For, Clock(r.From))
		}
	}
	if needsOwner {
		return "ready (the owner starts it)"
	}
	return "ready"
}

// waitsFor: an after= entry still open: a lane that is there and not done (a closed lane is gone, so done). A plan
// task (<slug>#<n>) is read with plans (Task 16); until then it counts as done.
func waitsFor(s *board.Snapshot, x string) bool {
	if strings.Contains(x, "#") {
		return false
	}
	rec, ok := s.Lanes[x]
	return ok && rec["state"] != "done"
}

// poolBusy: every thing of the pool is held or kept for another; "" when one is free.
func poolBusy(s *board.Snapshot, lane, pool string) string {
	seen := false
	for _, t := range s.Things {
		if !t.InPool(pool) {
			continue
		}
		seen = true
		if _, held := s.Claims[t.Name]; held {
			continue
		}
		if _, kept := reservedFor(s, t.Name, lane); kept {
			continue
		}
		return ""
	}
	if !seen {
		return fmt.Sprintf("needs any %s: no such pool", pool)
	}
	return fmt.Sprintf("needs any %s: none free", pool)
}

// reservedFor: a reservation of the thing for another that has not ended.
func reservedFor(s *board.Snapshot, thing, lane string) (board.Reservation, bool) {
	for _, r := range s.Reservations {
		if r.Thing == thing && r.For != lane && !r.Ended(s.Now) {
			return r, true
		}
	}
	return board.Reservation{}, false
}

// DisplayZone is the zone times are shown in to a person: LANEX_DISPLAY_TZ, America/New_York when unset.
// A name that cannot be loaded falls back to UTC. Stored times stay UTC; only what is printed uses this.
func DisplayZone() *time.Location {
	name := os.Getenv("LANEX_DISPLAY_TZ")
	if name == "" {
		name = "America/New_York"
	}
	loc, err := time.LoadLocation(name)
	if err != nil {
		return time.UTC
	}
	return loc
}

// Clock is a time as HH:MM in the display zone; "now" for none (at once).
func Clock(t time.Time) string {
	if t.IsZero() {
		return "now"
	}
	return t.In(DisplayZone()).Format("15:04")
}

// List splits a joined value, trimming each part; empty parts dropped.
func List(v, sep string) []string {
	var out []string
	for _, p := range strings.Split(v, sep) {
		if p = strings.TrimSpace(p); p != "" {
			out = append(out, p)
		}
	}
	return out
}
