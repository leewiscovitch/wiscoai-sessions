package lanes

import (
	"context"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"sort"
	"strings"
	"time"

	"github.com/leewiscovitch/wiscoai-sessions/internal/board"
	"github.com/leewiscovitch/wiscoai-sessions/internal/exit"
	"github.com/leewiscovitch/wiscoai-sessions/internal/gitx"
	"github.com/leewiscovitch/wiscoai-sessions/internal/kv"
)

const openUsage = `usage: lanex open <lane> --repo <path|name> [--task "<text>"] [--model <m>] [--needs "<text>"]`

// OpenCmd is `lanex open <lane> --repo <path|name> [--task] [--model] [--needs]` (commands.md): the lane's record
// first (one write: two hosts never both open one lane), then the worktree <repo path>-<lane> on a new branch from
// main, the repo's .lanex/open; prints the worktree's path.
func OpenCmd(args []string, stdout io.Writer) error {
	opts, rest, err := flags(args, map[string]string{"--repo": "--repo needs a path", "--task": "--task needs a text",
		"--model": "--model needs a name", "--needs": "--needs needs a text"})
	if err != nil {
		return err
	}
	if len(rest) > 1 {
		return exit.New(exit.Usage, "one lane at a time")
	}
	if len(rest) == 0 || opts["--repo"] == "" {
		return exit.New(exit.Usage, "%s", openUsage)
	}
	lane := rest[0]
	if !board.NameRE.MatchString(lane) {
		return exit.New(exit.Usage, "bad lane name '%s'", lane)
	}
	b, err := openBoard()
	if err != nil {
		return err
	}
	defer b.Close()
	b.Author = lane
	name, path, err := repoOf(b.Home, opts["--repo"])
	if err != nil {
		return err
	}
	if _, _, err := b.Read(); err != nil {
		return err
	}
	wt := path + "-" + lane
	if _, ok, _ := Load(b.Dir, lane); ok {
		return exit.New(exit.Refused, "lane %s exists", lane)
	}
	if _, err := gitx.Run(context.Background(), path, "show-ref", "--verify", "--quiet", "refs/heads/"+lane); err == nil {
		return exit.New(exit.Refused, "branch %s exists", lane)
	}
	if _, err := os.Lstat(wt); err == nil {
		return exit.New(exit.Refused, "%s exists", wt)
	}
	at := now()
	err = b.Write("open "+lane, func(tree string) error {
		if _, ok, _ := Load(tree, lane); ok {
			return exit.New(exit.Refused, "lane %s exists", lane)
		}
		return Save(tree, lane, map[string]string{"repo": name, "task": opts["--task"], "model": opts["--model"],
			"needs": opts["--needs"], "state": "queued", "note": "no session yet", "since": at, "host": b.Host})
	})
	if err != nil {
		return err
	}
	if err := addRepo(b.Home, name, path); err != nil {
		return err
	}
	b.Close() // the worktree and the repo's hook may take long: other commands of this host go on meanwhile
	if out, err := gitx.Run(context.Background(), path, "worktree", "add", "-q", wt, "-b", lane, "main"); err != nil {
		fmt.Fprint(os.Stderr, out)
		undoOpen(lane)
		return exit.New(exit.Failed, "git worktree add failed (%v)", err)
	}
	if hook := filepath.Join(path, ".lanex", "open"); isExec(hook) {
		cmd := exec.Command(hook, wt)
		cmd.Dir = path
		cmd.Stdout = os.Stderr
		cmd.Stderr = os.Stderr
		if err := cmd.Run(); err != nil {
			return exit.New(exit.Failed, ".lanex/open failed in %s", wt)
		}
	}
	fmt.Fprintln(stdout, wt)
	return nil
}

// undoOpen removes a lane record whose worktree could not be made.
func undoOpen(lane string) {
	b, err := board.Open(board.HomeDir())
	if err != nil {
		return
	}
	defer b.Close()
	b.Author = lane
	_ = b.Write("close "+lane, func(tree string) error {
		return os.Remove(filepath.Join(tree, "lanes", lane))
	})
}

func isExec(p string) bool {
	st, err := os.Stat(p)
	return err == nil && !st.IsDir() && st.Mode()&0o111 != 0
}

// repoOf is --repo's name and path: a path (it has a "/", or is a folder here and not a known name) becomes its
// last part and its real path; a name is looked up in repos.
func repoOf(home, arg string) (name, path string, err error) {
	repos, err := Repos(home)
	if err != nil {
		return "", "", err
	}
	if p, ok := repos[arg]; ok && !strings.Contains(arg, "/") {
		return arg, p, nil
	}
	if !strings.Contains(arg, "/") && arg != "." && arg != ".." {
		if st, err := os.Stat(arg); err != nil || !st.IsDir() {
			return "", "", exit.New(exit.Usage, "unknown repo '%s'", arg)
		}
	}
	st, err := os.Stat(filepath.Join(arg, ".git"))
	if err != nil || !st.IsDir() {
		return "", "", exit.New(exit.Usage, "%s is not a git repo's main checkout", arg)
	}
	abs, err := filepath.Abs(arg)
	if err == nil {
		abs, err = filepath.EvalSymlinks(abs)
	}
	if err != nil {
		return "", "", exit.New(exit.Usage, "cannot enter %s", arg)
	}
	name = filepath.Base(abs)
	if !board.NameRE.MatchString(name) {
		return "", "", exit.New(exit.Usage, "bad repo name '%s' (the folder's last part)", name)
	}
	if p, ok := repos[name]; ok && p != abs {
		return "", "", exit.New(exit.Refused, "repo name %s is %s here", name, p)
	}
	return name, abs, nil
}

// isState: one of the eight, or "open".
func isState(s string) bool {
	if s == "open" {
		return true
	}
	for _, x := range States {
		if x == s {
			return true
		}
	}
	return false
}

// quietUntil reads --quiet-until's value against the clock t: <n>m or <n>h from t, or a UTC time
// (YYYY-MM-DDTHH:MM[:SS]Z); the stored stamp, or exit 2.
func quietUntil(x string, t time.Time) (string, error) {
	if n := len(x); n >= 2 && (x[n-1] == 'm' || x[n-1] == 'h') {
		d, err := time.ParseDuration(x)
		if err == nil && d > 0 && strings.Trim(x[:n-1], "0123456789") == "" {
			return board.Stamp(t.Add(d)), nil
		}
	}
	for _, f := range []string{"2006-01-02T15:04Z", "2006-01-02T15:04:05Z"} {
		if u, err := time.Parse(f, x); err == nil {
			return board.Stamp(u), nil
		}
	}
	return "", exit.New(exit.Usage, "bad time '%s'", x)
}

// StateCmd is `lanex state [<lane>] <state> ["<note>"] [--quiet-until <time>]` (commands.md). --quiet-until goes
// with running only: a long run with no tool call, on which bin/lanex-watch says no QUIET until then
// (quiet_until=; any later state drops it).
func StateCmd(args []string, stdout io.Writer) error {
	const usage = `usage: lanex state [<lane>] <state> ["<note>"] [--quiet-until <time>]`
	var given, qu string
	clock, err := board.Now()
	if err != nil {
		return err
	}
	var rest []string
	for i := 0; i < len(args); i++ {
		if args[i] != "--quiet-until" {
			rest = append(rest, args[i])
			continue
		}
		if i+1 >= len(args) {
			return exit.New(exit.Usage, usage)
		}
		if qu, err = quietUntil(args[i+1], clock); err != nil {
			return err
		}
		i++
	}
	args = rest
	if len(args) >= 1 && !isState(args[0]) {
		given, args = args[0], args[1:]
	}
	if len(args) == 0 {
		return exit.New(exit.Usage, usage)
	}
	st := args[0]
	if !isState(st) {
		return exit.New(exit.Usage, "bad state '%s'", st)
	}
	if len(args) > 2 {
		return exit.New(exit.Usage, "too many arguments")
	}
	if qu != "" && st != "running" {
		return exit.New(exit.Usage, "--quiet-until goes with running")
	}
	note := ""
	if len(args) == 2 {
		note = kv.Clean(args[1])
	}
	if st == "open" {
		st = "queued"
	}
	b, err := openBoard()
	if err != nil {
		return err
	}
	defer b.Close()
	if given != "" && !board.NameRE.MatchString(given) {
		return exit.New(exit.Usage, "bad lane name '%s'", given)
	}
	lane, err := Resolve(b, given)
	if err != nil {
		return err
	}
	b.Author = lane
	pushed := ""
	if st == "stopped" {
		pushed = pushLane(b, lane)
	}
	at := now()
	return b.Write("state "+lane+" "+st, func(tree string) error {
		rec, err := mustLane(tree, lane)
		if err != nil {
			return err
		}
		SetState(rec, st, note, at)
		delete(rec, "quiet_until")
		if qu != "" {
			rec["quiet_until"] = qu
		}
		if pushed != "" {
			rec["pushed"] = pushed
		}
		if st == "waiting" && note != "" {
			rec["question"], rec["asked"] = note, at
		}
		return Save(tree, lane, rec)
	})
}

// SetState sets state= and note= (since= when either changed) and drops what the new state leaves behind
// (format.md: question= and asked= when leaving waiting; quiet_until= when leaving running; session=, boot=, pid=
// for queued, stopped, lost, done).
func SetState(rec map[string]string, st, note, at string) {
	if rec["state"] != st || rec["note"] != note {
		rec["since"] = at
	}
	if st != "running" {
		delete(rec, "quiet_until")
	}
	if st != "waiting" {
		delete(rec, "question")
		delete(rec, "asked")
	}
	switch st {
	case "queued", "stopped", "lost", "done":
		delete(rec, "session")
		delete(rec, "boot")
		delete(rec, "pid")
	}
	rec["state"], rec["note"] = st, note
}

// pushLane pushes the lane's branch to origin from its worktree on this host; returns the commit, or "" (a failure
// is a warning; a repo without origin or not here, nothing).
func pushLane(b *board.Board, lane string) string {
	rec, ok, _ := Load(b.Dir, lane)
	if !ok || rec["host"] != b.Host {
		return ""
	}
	repos, _ := Repos(b.Home)
	path, ok := repos[rec["repo"]]
	if !ok {
		return ""
	}
	wt := path + "-" + lane
	if _, err := gitx.Run(context.Background(), wt, "remote", "get-url", "origin"); err != nil {
		return ""
	}
	ctx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
	defer cancel()
	if _, err := gitx.Run(ctx, wt, "push", "-q", "origin", "refs/heads/"+lane+":refs/heads/"+lane); err != nil {
		fmt.Fprintf(os.Stderr, "lanex: warning: %s not pushed\n", lane)
		return ""
	}
	out, err := gitx.Run(context.Background(), wt, "rev-parse", "refs/heads/"+lane)
	if err != nil {
		return ""
	}
	return strings.TrimSpace(out)
}

// ShowCmd is `lanex show [<lane>]` (commands.md): the record, the worked-out worktree= and branch=, then the
// lane's claims, its commits not on main and its newest log entry.
func ShowCmd(args []string, stdout io.Writer) error {
	if len(args) > 1 {
		return exit.New(exit.Usage, "usage: lanex show [<lane>]")
	}
	b, err := openBoard()
	if err != nil {
		return err
	}
	defer b.Close()
	stale, asOf, err := b.Read()
	if err != nil {
		return err
	}
	given := ""
	if len(args) == 1 {
		given = args[0]
	}
	lane, err := Resolve(b, given)
	if err != nil {
		return err
	}
	rec, err := mustLane(b.Dir, lane)
	if err != nil {
		return err
	}
	if stale {
		fmt.Fprintln(stdout, board.StaleLine(asOf))
	}
	stdout.Write(kv.Format(LaneKeys, rec))
	repos, _ := Repos(b.Home)
	path, here := repos[rec["repo"]]
	wt := "-"
	if here {
		wt = path + "-" + lane
	}
	fmt.Fprintf(stdout, "worktree=%s\nbranch=%s\n", wt, lane)
	if snap, err := b.Snapshot(stale, asOf); err == nil {
		switch a := snap.Alive(lane); a {
		case "":
		case "silent":
			if bt, ok := snap.Beats[rec["host"]]; ok {
				fmt.Fprintf(stdout, "alive=silent since %s\n", board.Stamp(bt.Time))
			} else {
				fmt.Fprintln(stdout, "alive=silent (no beat)")
			}
		default:
			fmt.Fprintf(stdout, "alive=%s\n", a)
		}
	}
	fmt.Fprintln(stdout, "claims:")
	things, err := Things(b.Dir)
	if err != nil {
		return err
	}
	for _, t := range things {
		if c, held, _ := Claim(b.Dir, t.Name); held && c["lane"] == lane {
			fmt.Fprintln(stdout, holderLine(t.Name, c))
		}
	}
	fmt.Fprintln(stdout, "commits not on main:")
	if here {
		out, _ := gitx.Run(context.Background(), path, "log", "--oneline", "main..refs/heads/"+lane)
		fmt.Fprint(stdout, out)
	}
	fmt.Fprintln(stdout, "newest log entry:")
	newest := "-"
	if here {
		if m, _ := filepath.Glob(filepath.Join(wt, "docs", "log", "*-"+lane+"-*.md")); len(m) > 0 {
			sort.Strings(m)
			newest = m[len(m)-1]
		}
	}
	fmt.Fprintln(stdout, newest)
	return nil
}

// LogCmd is `lanex log <slug> [--lane <lane>]`: prints <worktree>/docs/log/<UTC date>-<HHMM>-<lane>-<slug>.md
// (makes the folder, not the file; a slug starting with "<lane>-" loses it).
func LogCmd(args []string, stdout io.Writer) error {
	opts, rest, err := flags(args, map[string]string{"--lane": "--lane needs a name"})
	if err != nil {
		return err
	}
	if len(rest) > 1 {
		return exit.New(exit.Usage, "one slug")
	}
	if len(rest) == 0 {
		return exit.New(exit.Usage, "usage: lanex log <slug> [--lane <lane>]")
	}
	slug := rest[0]
	if !board.NameRE.MatchString(slug) {
		return exit.New(exit.Usage, "bad slug '%s'", slug)
	}
	t, err := board.Now()
	if err != nil {
		return err
	}
	b, err := board.Open(board.HomeDir())
	if err != nil {
		return err
	}
	defer b.Close()
	lane, err := Resolve(b, opts["--lane"])
	if err != nil {
		return err
	}
	rec, err := mustLane(b.Dir, lane)
	if err != nil {
		return err
	}
	path, err := Repo(rec["repo"])
	if err != nil {
		return err
	}
	slug = strings.TrimPrefix(slug, lane+"-")
	dir := filepath.Join(path+"-"+lane, "docs", "log")
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return exit.New(exit.Failed, "cannot make %s", dir)
	}
	fmt.Fprintf(stdout, "%s/%s-%s-%s.md\n", dir, t.Format("2006-01-02-1504"), lane, slug)
	return nil
}

// AskCmd is `lanex ask "<question>" [--lane <lane>]`: a question asked without the dialog; the lane waits.
func AskCmd(args []string, stdout io.Writer) error {
	opts, rest, err := flags(args, map[string]string{"--lane": "--lane needs a name"})
	if err != nil {
		return err
	}
	if len(rest) != 1 || strings.TrimSpace(rest[0]) == "" {
		return exit.New(exit.Usage, `usage: lanex ask "<question>" [--lane <lane>]`)
	}
	question := kv.Clean(rest[0])
	b, err := openBoard()
	if err != nil {
		return err
	}
	defer b.Close()
	lane, err := Resolve(b, opts["--lane"])
	if err != nil {
		return err
	}
	b.Author = lane
	at := now()
	return b.Write("ask "+lane, func(tree string) error {
		rec, err := mustLane(tree, lane)
		if err != nil {
			return err
		}
		SetState(rec, "waiting", rec["note"], at)
		rec["question"], rec["asked"] = question, at
		return Save(tree, lane, rec)
	})
}
