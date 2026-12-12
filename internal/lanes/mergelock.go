package lanes

import (
	"fmt"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"syscall"
	"time"

	"github.com/leewiscovitch/wiscoai-sessions/internal/exit"
	"github.com/leewiscovitch/wiscoai-sessions/internal/queue"
)

// The merge lock (commands.md "lanex merge", "lanex push"): one merge or push to main at a time per repo on this
// host, an flock on <git dir>/lanex-merge.lock of the main checkout, held from the fetch to the fast-forward; the
// file says who holds it (pid=, lane=, cmd=, since= in UTC). Why: a merge's check runs for minutes; a second merge
// or a direct push landing meanwhile made the first one's push be refused, and two lanes could keep losing to each
// other (2026-12-12). With the lock they queue. The file is opened close-on-exec, so a check or an ssh left behind
// by git never holds it after lanex is gone.
type mergeLock struct {
	f    *os.File
	path string
}

// lockFields reads the lock file's key=value lines.
func lockFields(path string) map[string]string {
	m := map[string]string{}
	b, _ := os.ReadFile(path)
	for _, l := range strings.Split(string(b), "\n") {
		if k, v, ok := strings.Cut(l, "="); ok {
			if _, seen := m[k]; !seen {
				m[k] = v
			}
		}
	}
	return m
}

// lockHolder is who the lock file names, for a person: "the merge of <lane> (since HH:MM <zone>)".
func lockHolder(m map[string]string) string {
	var s string
	switch m["cmd"] {
	case "merge":
		lane := m["lane"]
		if lane == "" {
			lane = "-"
		}
		s = "the merge of " + lane
	case "push":
		s = "the push of main"
	default:
		return "another merge or push"
	}
	if t, err := time.Parse(time.RFC3339, m["since"]); err == nil {
		s += " (since " + t.In(queue.DisplayZone()).Format("15:04 MST") + ")"
	}
	return s
}

// pidRuns: the process exists (a process of another user still counts).
func pidRuns(pid string) bool {
	n, err := strconv.Atoi(pid)
	if err != nil || n <= 0 {
		return false
	}
	err = syscall.Kill(n, 0)
	return err == nil || err == syscall.EPERM
}

// lanexPID: the pid runs and is a lanex (a pid reused by another program after a kill -9 is not a holder).
func lanexPID(pid string) bool {
	if !pidRuns(pid) {
		return false
	}
	b, err := os.ReadFile("/proc/" + pid + "/cmdline")
	return err == nil && strings.Contains(string(b), "lanex")
}

// takeLock waits for the repo's merge lock (said once on stderr), or refuses at once when noWait (exit 1); a holder
// whose pid is gone is taken over (an orphaned child may still hold the flock). cmd is merge or push.
func takeLock(repo, cmd, lane string, noWait bool) (*mergeLock, error) {
	gd, err := g(repo, "rev-parse", "--absolute-git-dir")
	if err != nil {
		return nil, exit.New(exit.Failed, "cannot find the git folder of %s", repo)
	}
	path := filepath.Join(strings.TrimSpace(gd), "lanex-merge.lock")
	f, err := os.OpenFile(path, os.O_RDWR|os.O_CREATE, 0o644)
	if err != nil {
		return nil, exit.New(exit.Failed, "cannot open %s", path)
	}
	me := strconv.Itoa(os.Getpid())
	said := false
	for {
		m := lockFields(path)
		pid := m["pid"]
		if syscall.Flock(int(f.Fd()), syscall.LOCK_EX|syscall.LOCK_NB) == nil {
			// free, unless a live lanex took it over from a gone holder and still runs
			if pid == me || !lanexPID(pid) {
				break
			}
		} else if pid != "" && !pidRuns(pid) {
			fmt.Fprintf(os.Stderr, "lanex: the merge lock's holder (pid %s) is gone; taking it over\n", pid)
			break
		}
		if noWait {
			f.Close()
			return nil, exit.New(exit.Refused, "busy: %s holds the merge lock; nothing done (--no-wait)", lockHolder(m))
		}
		if !said {
			fmt.Fprintf(os.Stderr, "lanex: waiting for %s\n", lockHolder(m))
			said = true
		}
		time.Sleep(time.Second)
	}
	text := fmt.Sprintf("pid=%s\nlane=%s\ncmd=%s\nsince=%s\n", me, lane, cmd, time.Now().UTC().Format("2006-01-02T15:04:05Z"))
	if err := f.Truncate(0); err == nil {
		_, err = f.WriteAt([]byte(text), 0)
	}
	if err != nil {
		f.Close()
		return nil, exit.New(exit.Failed, "cannot write %s", path)
	}
	return &mergeLock{f: f, path: path}, nil
}

// release empties the lock file when it still names this process, and lets the flock go.
func (l *mergeLock) release() {
	if lockFields(l.path)["pid"] == strconv.Itoa(os.Getpid()) {
		l.f.Truncate(0)
	}
	l.f.Close()
}
