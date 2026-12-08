package lanes

import (
	"bufio"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"time"

	"github.com/leewiscovitch/wiscoai-sessions/internal/board"
	"github.com/leewiscovitch/wiscoai-sessions/internal/exit"
	"github.com/leewiscovitch/wiscoai-sessions/internal/kv"
)

// CloseCmd is `lanex close [<lane>] [--gone]` (commands.md): removes the worktree, the branch (on origin too) and
// the lane, its record kept in closed/; refused, each reason named, while anything in it would be lost. --gone (the
// owner's word: the lane's host is dead) moves only the record, the claims' check kept.
func CloseCmd(args []string, stdout io.Writer) error {
	lane, _, repo, opts, err := laneHere(args, "--gone")
	if err != nil {
		return err
	}
	gone := opts["--gone"] != ""
	var why []string
	if !gone {
		if why, err = closeReasons(lane, repo); err != nil {
			return err
		}
	}
	b, err := openBoard()
	if err != nil {
		return err
	}
	if _, _, err := b.Read(); err != nil {
		b.Close()
		return err
	}
	why = append(heldBy(b.Dir, lane), why...)
	b.Close()
	if len(why) > 0 {
		return exit.New(exit.Refused, "lane %s not closed:\n%s", lane, strings.Join(why, "\n"))
	}
	if !gone {
		if err := removeLane(lane, repo); err != nil {
			return err
		}
	}
	b, err = openBoard()
	if err != nil {
		return err
	}
	defer b.Close()
	b.Author = callerOrDash(b)
	if b.Author == "-" {
		b.Author = lane
	}
	t, _ := board.Now()
	return b.Write("close "+lane, func(tree string) error {
		rec, err := mustLane(tree, lane)
		if err != nil {
			return err
		}
		if held := heldBy(tree, lane); len(held) > 0 {
			return exit.New(exit.Refused, "lane %s not closed:\n%s", lane, strings.Join(held, "\n"))
		}
		rec["ended"] = board.Stamp(t)
		rec["held"], rec["time"] = history(b, lane, t)
		name := closedName(tree, t, lane)
		if err := kv.Save(filepath.Join(tree, "closed", name), append(LaneKeys, "ended", "held", "time"), rec); err != nil {
			return exit.New(exit.Failed, "cannot write closed/%s: %v", name, err)
		}
		if err := os.Remove(filepath.Join(tree, "lanes", lane)); err != nil {
			return exit.New(exit.Failed, "cannot remove lanes/%s: %v", lane, err)
		}
		return nil
	})
}

// heldBy: a line per thing the lane holds.
func heldBy(tree, lane string) []string {
	var why []string
	things, _ := Things(tree)
	for _, t := range things {
		if c, held, _ := Claim(tree, t.Name); held && c["lane"] == lane {
			why = append(why, fmt.Sprintf("claim held: %s (lanex release %s)", t.Name, t.Name))
		}
	}
	return why
}

// closeReasons is the script's list of what close would lose, checked in the worktree and the repo.
func closeReasons(lane, repo string) ([]string, error) {
	var why []string
	wt := repo + "-" + lane
	st, err := os.Stat(wt)
	haveWT := err == nil && st.IsDir()
	if haveWT {
		here, _ := os.Getwd()
		here, _ = filepath.EvalSymlinks(here)
		w, _ := filepath.EvalSymlinks(wt)
		if here == w || strings.HasPrefix(here, w+"/") {
			return nil, exit.New(exit.Refused, "run close from outside %s", wt)
		}
		if files := dirty(wt); files != "" {
			why = append(why, "dirty: "+strings.ReplaceAll(files, "\n", ", "))
		}
		// commits made on a detached HEAD or another branch are on no lane branch: removing the worktree loses them
		if head, _ := g(wt, "symbolic-ref", "-q", "HEAD"); strings.TrimSpace(head) != "refs/heads/"+lane {
			why = append(why, fmt.Sprintf("elsewhere: %s is not on branch %s (git -C %s switch %s)", wt, lane, wt, lane))
		}
		for _, t := range []string{"rebase-merge", "rebase-apply", "MERGE_HEAD"} {
			p, _ := g(wt, "rev-parse", "--git-path", t)
			p = strings.TrimSpace(p)
			if !filepath.IsAbs(p) {
				p = filepath.Join(wt, p)
			}
			if _, err := os.Stat(p); err == nil {
				why = append(why, fmt.Sprintf("unfinished: a %s stopped in %s", strings.SplitN(t, "-", 2)[0], wt))
			}
		}
		// ignored files (.env, keys, build output) are deleted by worktree remove without a word, but not those
		// the repo names in .lanex/disposable (what its .lanex/open makes)
		out, _ := g(wt, "status", "--porcelain", "--ignored=matching")
		var ign []string
		for _, l := range strings.Split(out, "\n") {
			if f, ok := strings.CutPrefix(l, "!! "); ok && !disposable(repo, f) {
				ign = append(ign, f)
			}
		}
		if len(ign) > 0 {
			why = append(why, "ignored files that close would delete: "+strings.Join(ign, ", "))
		}
	}
	if _, err := g(repo, "show-ref", "--verify", "--quiet", "refs/heads/"+lane); err == nil {
		out, err := g(repo, "rev-list", "--count", "main..refs/heads/"+lane)
		if err != nil {
			return nil, exit.New(exit.Failed, "git rev-list failed")
		}
		if n := strings.TrimSpace(out); n != "0" {
			why = append(why, fmt.Sprintf("unmerged: %s commit(s) of %s not on main (lanex merge %s)", n, lane, lane))
		}
	}
	// a lane branch a session pushed: compared by patch (git cherry), since merge rebases
	if pushedBranch(repo, lane) {
		if _, err := gnet(repo, "fetch", "-q", "origin", "+refs/heads/"+lane+":refs/remotes/origin/"+lane); err != nil {
			return nil, exit.New(exit.Failed, "git fetch origin %s failed", lane)
		}
		out, _ := g(repo, "cherry", "main", "refs/remotes/origin/"+lane)
		n := 0
		for _, l := range strings.Split(out, "\n") {
			if strings.HasPrefix(l, "+") {
				n++
			}
		}
		if n > 0 {
			why = append(why, fmt.Sprintf("pushed: %d commit(s) of origin/%s not on main", n, lane))
		}
	}
	return why, nil
}

// pushedBranch: origin exists and has the lane's branch.
func pushedBranch(repo, lane string) bool {
	if _, err := g(repo, "remote", "get-url", "origin"); err != nil {
		return false
	}
	_, err := gnet(repo, "ls-remote", "--exit-code", "--heads", "origin", lane)
	return err == nil
}

// removeLane removes the worktree, the branch and origin's branch.
func removeLane(lane, repo string) error {
	wt := repo + "-" + lane
	if st, err := os.Stat(wt); err == nil && st.IsDir() {
		// ignored files go with it (checked above: only disposable ones); anything changed since is refused
		if _, err := g(repo, "worktree", "remove", wt); err != nil {
			return exit.New(exit.Failed, "git worktree remove %s failed", wt)
		}
	} else {
		g(repo, "worktree", "prune")
	}
	if _, err := g(repo, "show-ref", "--verify", "--quiet", "refs/heads/"+lane); err == nil {
		if _, err := g(repo, "branch", "-q", "-D", lane); err != nil {
			return exit.New(exit.Failed, "git branch -D %s failed", lane)
		}
	}
	if pushedBranch(repo, lane) {
		if _, err := gnet(repo, "push", "-q", "origin", "--delete", lane); err != nil {
			return exit.New(exit.Failed, "git push origin --delete %s failed", lane)
		}
	}
	return nil
}

// disposable: the path matches a line of <repo>/.lanex/disposable (a glob; "*" crosses "/", as the script's case).
func disposable(repo, path string) bool {
	f, err := os.Open(filepath.Join(repo, ".lanex", "disposable"))
	if err != nil {
		return false
	}
	defer f.Close()
	sc := bufio.NewScanner(f)
	for sc.Scan() {
		pat := sc.Text()
		if pat == "" || strings.HasPrefix(pat, "#") {
			continue
		}
		if globAll(pat, path) {
			return true
		}
	}
	return false
}

// globAll matches like a shell's case pattern: "*" any run of characters ("/" too), "?" one, the rest literal.
func globAll(pat, s string) bool {
	if pat == "" {
		return s == ""
	}
	switch pat[0] {
	case '*':
		for i := 0; i <= len(s); i++ {
			if globAll(pat[1:], s[i:]) {
				return true
			}
		}
		return false
	case '?':
		return s != "" && globAll(pat[1:], s[1:])
	default:
		return s != "" && s[0] == pat[0] && globAll(pat[1:], s[1:])
	}
}

// closedName is <date>-<lane>, or -2, -3 when one of that name is there that day.
func closedName(tree string, t time.Time, lane string) string {
	base := t.UTC().Format("2006-01-02") + "-" + lane
	name := base
	for n := 2; ; n++ {
		if _, err := os.Stat(filepath.Join(tree, "closed", name)); err != nil {
			return name
		}
		name = base + "-" + strconv.Itoa(n)
	}
}

// history works out from the journal what a closed lane held and for how long ("<thing> <seconds>", joined by ", ")
// and the seconds spent in each state ("<state> <seconds>"), since its record was last made.
func history(b *board.Board, lane string, end time.Time) (held, times string) {
	out, err := g(b.Dir, "log", "--reverse", "-p", "--format=@@C\t%cI", "--", "lanes/"+lane)
	if err != nil {
		return "", ""
	}
	var born time.Time
	var at time.Time
	type span struct {
		state string
		from  time.Time
	}
	var spans []span
	for _, l := range strings.Split(out, "\n") {
		switch {
		case strings.HasPrefix(l, "@@C\t"):
			at, _ = time.Parse(time.RFC3339, strings.TrimPrefix(l, "@@C\t"))
		case strings.HasPrefix(l, "new file mode"):
			born, spans = at, nil
		case strings.HasPrefix(l, "+state="):
			spans = append(spans, span{strings.TrimPrefix(l, "+state="), at})
		}
	}
	secs := map[string]int64{}
	var order []string
	for i, s := range spans {
		till := end
		if i+1 < len(spans) {
			till = spans[i+1].from
		}
		if _, ok := secs[s.state]; !ok {
			order = append(order, s.state)
		}
		secs[s.state] += max(0, int64(till.Sub(s.from).Seconds()))
	}
	var tp []string
	for _, s := range order {
		tp = append(tp, fmt.Sprintf("%s %d", s, secs[s]))
	}
	// what it held: the journal's subjects since the record was made
	out, err = g(b.Dir, "log", "--reverse", "--format=%cI\t%s")
	if err != nil {
		return "", strings.Join(tp, ", ")
	}
	since := map[string]time.Time{}
	hold := map[string]int64{}
	var things []string
	stop := func(thing string, t time.Time) {
		if from, ok := since[thing]; ok {
			hold[thing] += max(0, int64(t.Sub(from).Seconds()))
			delete(since, thing)
		}
	}
	for _, l := range strings.Split(out, "\n") {
		ts, subj, ok := strings.Cut(l, "\t")
		if !ok {
			continue
		}
		t, _ := time.Parse(time.RFC3339, ts)
		if t.Before(born) {
			continue
		}
		f := strings.Fields(subj)
		if len(f) < 2 || f[1] != lane {
			continue
		}
		switch {
		case f[0] == "claim" && len(f) == 3:
			if _, seen := hold[f[2]]; !seen {
				things = append(things, f[2])
				hold[f[2]] = 0
			}
			since[f[2]] = t
		case (f[0] == "release" || f[0] == "return" || f[0] == "pass") && len(f) == 3:
			stop(f[2], t)
		case f[0] == "finish":
			for th := range since {
				stop(th, t)
			}
		}
	}
	for th := range since {
		stop(th, end)
	}
	var hp []string
	for _, th := range things {
		hp = append(hp, fmt.Sprintf("%s %d", th, hold[th]))
	}
	return strings.Join(hp, ", "), strings.Join(tp, ", ")
}
