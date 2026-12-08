// Package hook is `lanex hook <event>` (commands.md, hooks.md): the session program's events turned into the
// lane's state, so the board says what a session does without the session saying it. A hook always exits 0,
// prints nothing and is done within Deadline, whatever happens: no lane, no board, no network, bad input. A write
// it cannot send waits in $LANEX_HOME/pending for the next command.
package hook

import (
	"encoding/json"
	"io"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"time"

	"github.com/leewiscovitch/wiscoai-sessions/internal/board"
	"github.com/leewiscovitch/wiscoai-sessions/internal/kv"
	"github.com/leewiscovitch/wiscoai-sessions/internal/lanes"
)

// Deadline is a hook's whole run.
const Deadline = 2 * time.Second

// Events are the hook's events and what each answers to in hooks.md.
var Events = map[string]bool{"start": true, "ask": true, "prompt": true, "turn-end": true, "end": true}

// input is the part of an event's JSON the hooks read.
type input struct {
	SessionID string `json:"session_id"`
	Cwd       string `json:"cwd"`
	AgentID   string `json:"agent_id"`
	Reason    string `json:"reason"`
	ToolInput struct {
		Questions []struct {
			Question string `json:"question"`
		} `json:"questions"`
	} `json:"tool_input"`
}

// Event is what a hook writes, kept whole so it can wait in pending and be sent later as it was.
type Event struct {
	Name, Time, Session, Cwd, Question, Reason, Boot, PID string
}

// Cmd is `lanex hook <event>`. It returns nil whatever happens: the session must never be stopped by it.
func Cmd(args []string, stdout io.Writer) (err error) {
	defer func() {
		recover() // nothing a hook meets may reach the session
		err = nil
	}()
	deadline := time.Now().Add(Deadline)
	if len(args) != 1 || !Events[args[0]] {
		return nil
	}
	data := readStdin(deadline.Add(-Deadline / 2))
	var in input
	if json.Unmarshal(data, &in) != nil || in.SessionID == "" {
		return nil
	}
	if in.AgentID != "" && args[0] != "ask" {
		return nil // a subagent's own events are not the session's; its question is
	}
	now, err := board.Now()
	if err != nil {
		return nil
	}
	ev := Event{Name: args[0], Time: board.Stamp(now), Session: in.SessionID, Cwd: in.Cwd, Reason: in.Reason}
	if ev.Cwd == "" {
		ev.Cwd, _ = os.Getwd()
	}
	if ev.Name == "ask" {
		var qs []string
		for _, q := range in.ToolInput.Questions {
			if t := strings.TrimSpace(kv.Clean(q.Question)); t != "" {
				qs = append(qs, t)
			}
		}
		ev.Question = strings.Join(qs, " / ")
	}
	if ev.Name == "start" {
		ev.Boot, ev.PID = board.BootID(), sessionPID()
	}
	Send(board.HomeDir(), ev, deadline)
	return nil
}

// readStdin reads the event's JSON, giving up at until (a hook started with no input never hangs).
func readStdin(until time.Time) []byte {
	got := make(chan []byte, 1)
	go func() {
		data, _ := io.ReadAll(io.LimitReader(os.Stdin, 1<<20))
		got <- data
	}()
	select {
	case data := <-got:
		return data
	case <-time.After(time.Until(until)):
		return nil
	}
}

// Send writes the event to its lane: found in the local copy (no network for a session with no lane), applied
// there first (no change, no write), then written through the board within the deadline; a write that cannot be
// sent goes to pending.
func Send(home string, ev Event, deadline time.Time) {
	tree := filepath.Join(home, "board")
	if _, err := os.Stat(filepath.Join(tree, ".git")); err != nil {
		return
	}
	host := board.Host()
	lane, bySession := Find(home, tree, host, ev)
	if lane == "" {
		return
	}
	rec, ok, err := lanes.Load(tree, lane)
	if err != nil || !ok {
		return
	}
	before := rec["state"]
	if !Apply(rec, ev, host, bySession) {
		return
	}
	b, err := board.OpenUntil(home, deadline)
	if err != nil {
		addPending(home, ev, lane, host, before)
		return
	}
	defer b.Close()
	if err := write(b, ev, lane, host, ""); err != nil {
		addPending(home, ev, lane, host, before)
	}
}

// write is one event's write on the board: the lane read fresh, the event applied, saved; nothing when the lane is
// gone or nothing changed. wantState, when set, is the state the lane must still be in (a pending write).
func write(b *board.Board, ev Event, lane, host, wantState string) error {
	b.Author = lane
	return b.Write("hook-"+ev.Name+" "+lane, func(tree string) error {
		rec, ok, err := lanes.Load(tree, lane)
		if err != nil || !ok {
			return err
		}
		if wantState != "" && (rec["state"] != wantState || (ev.Name != "start" && rec["host"] != host)) {
			return nil // the lane moved on since the hook ran: dropped
		}
		bySession := rec["session"] == ev.Session && rec["host"] == host
		if !Apply(rec, ev, host, bySession) {
			return nil
		}
		return lanes.Save(tree, lane, rec)
	})
}

// Find is the event's lane in a tree: the lane whose session= is the event's on this host; else the lane whose
// worktree on this host holds the event's folder.
func Find(home, tree, host string, ev Event) (lane string, bySession bool) {
	names := lanes.LaneNames(tree)
	for _, l := range names {
		rec, ok, _ := lanes.Load(tree, l)
		if ok && rec["session"] == ev.Session && rec["host"] == host {
			return l, true
		}
	}
	cwd, err := filepath.EvalSymlinks(ev.Cwd)
	if err != nil {
		return "", false
	}
	repos, _ := lanes.Repos(home)
	for _, l := range names {
		rec, ok, _ := lanes.Load(tree, l)
		if !ok {
			continue
		}
		path, ok := repos[rec["repo"]]
		if !ok {
			continue
		}
		wt, err := filepath.EvalSymlinks(path + "-" + l)
		if err == nil && (cwd == wt || strings.HasPrefix(cwd, wt+"/")) {
			return l, false
		}
	}
	return "", false
}

// Apply changes a lane's record for an event (commands.md, "lanex hook"); false when nothing changed. A lane found
// only by its folder, whose session= is another session's, is left alone by all but start.
func Apply(rec map[string]string, ev Event, host string, bySession bool) bool {
	before := string(kv.Format(lanes.LaneKeys, rec))
	if ev.Name != "start" && !bySession && rec["session"] != "" && rec["session"] != ev.Session {
		return false
	}
	st := rec["state"]
	switch ev.Name {
	case "start":
		if rec["session"] == ev.Session && rec["host"] == host {
			return false
		}
		switch st {
		case "queued", "stopped", "lost", "idle", "running":
			lanes.SetState(rec, "running", rec["note"], ev.Time)
		}
		rec["session"], rec["host"], rec["boot"], rec["pid"] = ev.Session, host, ev.Boot, ev.PID
		delete(rec, "started")
	case "ask":
		lanes.SetState(rec, "waiting", rec["note"], ev.Time)
		rec["question"], rec["asked"] = ev.Question, ev.Time
	case "prompt":
		if st == "waiting" || st == "idle" {
			lanes.SetState(rec, "running", rec["note"], ev.Time)
		}
	case "turn-end":
		if st == "running" {
			lanes.SetState(rec, "idle", rec["note"], ev.Time)
		}
	case "end":
		if ev.Reason == "clear" {
			return false
		}
		switch st {
		case "stopped", "done", "queued":
		default:
			lanes.SetState(rec, "stopped", "session ended", ev.Time)
		}
	}
	return string(kv.Format(lanes.LaneKeys, rec)) != before
}

// sessionPID is the session program's process id: $LANEX_SESSION_PID (a test's seam), else the nearest ancestor
// of this hook whose command line is the session program's (hooks.md, "The session's process"), else "".
func sessionPID() string {
	if p := os.Getenv("LANEX_SESSION_PID"); p != "" {
		return p
	}
	pid := os.Getppid()
	for i := 0; i < 8 && pid > 1; i++ {
		data, err := os.ReadFile("/proc/" + strconv.Itoa(pid) + "/cmdline")
		if err != nil {
			return ""
		}
		if isSessionProgram(strings.Split(strings.TrimRight(string(data), "\x00"), "\x00")) {
			return strconv.Itoa(pid)
		}
		pid = parentOf(pid)
	}
	return ""
}

// isSessionProgram: a session's own process. Seen 2026-12-08 on a host that serves sessions by remote control:
// the session is `<home>/.local/share/claude/versions/<version> --print ... --session-id ...` (its first word's
// last part is a version, not "claude"), and above it runs `claude remote-control`, the server every session of
// the host shares: never taken for the session. A session started by hand is `claude [...]`.
func isSessionProgram(argv []string) bool {
	if len(argv) == 0 {
		return false
	}
	for _, a := range argv {
		if a == "remote-control" || a == "rc" {
			return false
		}
	}
	first := argv[0]
	if filepath.Base(first) == "claude" || strings.Contains(first, "/claude/versions/") {
		return true
	}
	// run by node: the package's script is the second word
	return len(argv) > 1 && (strings.Contains(argv[1], "@anthropic-ai/claude-code") || strings.Contains(argv[1], "claude-code/cli"))
}

// parentOf reads a process's parent from /proc/<pid>/stat (its fourth field, after the name in brackets).
func parentOf(pid int) int {
	data, err := os.ReadFile("/proc/" + strconv.Itoa(pid) + "/stat")
	if err != nil {
		return 0
	}
	s := string(data)
	i := strings.LastIndexByte(s, ')')
	if i < 0 {
		return 0
	}
	f := strings.Fields(s[i+1:])
	if len(f) < 2 {
		return 0
	}
	p, _ := strconv.Atoi(f[1])
	return p
}
