// Package beat is alive or not (format.md, "The beat"): this host's check of its lanes' sessions (the boot id the
// same, the process there), the lanes found gone written lost, and the beat ref that tells other hosts which lanes
// are alive here. A claim is never freed by it: a lost lane keeps what it held.
package beat

import (
	"errors"
	"io"
	"strconv"
	"syscall"
	"time"

	"github.com/leewiscovitch/wiscoai-sessions/internal/board"
	"github.com/leewiscovitch/wiscoai-sessions/internal/exit"
	"github.com/leewiscovitch/wiscoai-sessions/internal/lanes"
)

func init() {
	board.Housekeep = func(b *board.Board) {
		if b.Refresh() == nil { // the check reads the primary's board, not an old copy
			_ = writeLost(b)
		}
	}
}

// NeverStarted is how long a lane started by `start` may go without its session's start hook.
const NeverStarted = 2 * time.Minute

// Lost is a lane of this host found gone, and why (its note).
type Lost struct{ Lane, Why string }

// Check reads the local copy for the lanes whose session is on host: alive, or lost and why (format.md: a boot id
// that changed, "host restarted"; a process that is gone, "session gone"; started= and no session= for two
// minutes, "never started"). A lane already lost, stopped, queued or done is neither.
func Check(b *board.Board, host string) (alive []string, lost []Lost) {
	now, _ := board.Now()
	boot := board.BootID()
	for _, name := range lanes.LaneNames(b.Dir) {
		rec, ok, _ := lanes.Load(b.Dir, name)
		if !ok || rec["host"] != host {
			continue
		}
		switch rec["state"] {
		case "lost", "stopped", "queued", "done":
			continue
		}
		if why := gone(rec, boot, now); why != "" {
			lost = append(lost, Lost{name, why})
		} else if rec["session"] != "" {
			alive = append(alive, name)
		}
	}
	return alive, lost
}

// gone is why a lane of this host is lost, or "" when it is not.
func gone(rec map[string]string, boot string, now time.Time) string {
	if rec["session"] == "" {
		if started, err := time.Parse(time.RFC3339, rec["started"]); err == nil && now.Sub(started) >= NeverStarted {
			return "never started"
		}
		return ""
	}
	if rec["boot"] != "" && rec["boot"] != boot {
		return "host restarted"
	}
	if rec["pid"] != "" && !processThere(rec["pid"]) {
		return "session gone"
	}
	return ""
}

// processThere: a process of that id exists (signal 0; one of another user answers EPERM, still there).
func processThere(pid string) bool {
	n, err := strconv.Atoi(pid)
	if err != nil || n <= 0 {
		return false
	}
	err = syscall.Kill(n, 0)
	return err == nil || errors.Is(err, syscall.EPERM)
}

// writeLost writes lost for each lane of this host found gone, one commit each ("lost <lane>"), checked again on
// the primary's board inside the write.
func writeLost(b *board.Board) error {
	_, lost := Check(b, b.Host)
	author := b.Author
	defer func() { b.Author = author }()
	for _, l := range lost {
		at, _ := board.Now()
		b.Author = l.Lane
		err := b.Write("lost "+l.Lane, func(tree string) error {
			rec, ok, err := lanes.Load(tree, l.Lane)
			if err != nil || !ok || rec["host"] != b.Host {
				return err
			}
			switch rec["state"] {
			case "lost", "stopped", "queued", "done":
				return nil
			}
			why := gone(rec, board.BootID(), at)
			if why == "" {
				return nil
			}
			lanes.SetState(rec, "lost", why, board.Stamp(at))
			delete(rec, "started")
			return lanes.Save(tree, l.Lane, rec)
		})
		if err != nil {
			return err
		}
	}
	return nil
}

// Cmd is `lanex beat`: this host's check, the lanes found gone written lost, then refs/beats/<host> pushed with
// the time, the boot id and the lanes found alive. Prints nothing; the primary out of reach: exit 3.
func Cmd(args []string, stdout io.Writer) error {
	if len(args) != 0 {
		return exit.New(exit.Usage, "usage: lanex beat")
	}
	b, err := board.Open(board.HomeDir())
	if err != nil {
		return err
	}
	defer b.Close()
	if stale, _, err := b.Read(); err != nil {
		return err
	} else if stale {
		return exit.New(exit.Failed, "the board's primary %s is not reachable; nothing written", b.Primary())
	}
	if err := writeLost(b); err != nil {
		return err
	}
	alive, _ := Check(b, b.Host)
	now, _ := board.Now()
	if err := b.PushBeat(board.Beat{Host: b.Host, Time: now, Boot: board.BootID(), Lanes: alive}); err != nil {
		return exit.New(exit.Failed, "the beat was not pushed to %s: %v", b.Primary(), err)
	}
	return nil
}
