package lanes

import (
	"context"
	"errors"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"time"

	"github.com/leewiscovitch/wiscoai-sessions/internal/exit"
	"github.com/leewiscovitch/wiscoai-sessions/internal/gitx"
)

// netTimeout bounds a git call of merge and close that talks to origin.
const netTimeout = 60 * time.Second

// g runs git in dir (local calls under gitx's own bound).
func g(dir string, args ...string) (string, error) {
	return gitx.Run(context.Background(), dir, args...)
}

// gnet runs git in dir under netTimeout.
func gnet(dir string, args ...string) (string, error) {
	ctx, cancel := context.WithTimeout(context.Background(), netTimeout)
	defer cancel()
	return gitx.Run(ctx, dir, args...)
}

// dirty: the folder's changed and untracked files, one per line; empty when clean.
func dirty(dir string) string {
	out, _ := g(dir, "status", "--porcelain", "--untracked-files=all")
	var files []string
	for _, l := range strings.Split(out, "\n") {
		if len(l) > 3 {
			files = append(files, l[3:])
		}
	}
	return strings.Join(files, "\n")
}

// laneHere is what merge and close start from: the lane (from the arguments), its record from the primary's board,
// refused on a host that is not the lane's (unless gone), and its repo's path on this host ("" when gone and not
// here). The board's lock is let go before it returns: merge and close run long git commands.
func laneHere(args []string, bools ...string) (lane string, rec map[string]string, path string, opts map[string]string, err error) {
	b, err := openBoard()
	if err != nil {
		return
	}
	defer b.Close()
	if _, _, err = b.Read(); err != nil {
		return
	}
	if lane, opts, err = laneArg(b, args, bools...); err != nil {
		return
	}
	if rec, err = mustLane(b.Dir, lane); err != nil {
		return
	}
	gone := opts["--gone"] != ""
	if h := rec["host"]; h != "" && h != b.Host && !gone {
		err = exit.New(exit.Refused, "lane %s is on %s", lane, h)
		return
	}
	repos, _ := Repos(b.Home)
	p, ok := repos[rec["repo"]]
	if !ok {
		if !gone {
			err = exit.New(exit.Failed, "lane %s: its repo %s is not in %s/repos on this host", lane, rec["repo"], b.Home)
		}
		return
	}
	if _, serr := os.Stat(filepath.Join(p, ".git")); serr != nil && !gone {
		err = exit.New(exit.Failed, "lane %s: its repo '%s' is not a main checkout", lane, p)
		return
	}
	path = p
	return
}

// fetchOrigin fetches origin; main must not hold commits origin lacks (the lane, rebased onto origin/main, would
// leave them out).
func fetchOrigin(repo string) error {
	if _, err := gnet(repo, "fetch", "-q", "origin"); err != nil {
		return exit.New(exit.Failed, "git fetch failed")
	}
	if _, err := g(repo, "merge-base", "--is-ancestor", "main", "origin/main"); err != nil {
		return exit.New(exit.Refused, "main in %s has unpushed commits; push or drop them first", repo)
	}
	return nil
}

// rebaseIn rebases the checkout in dir onto base. Any failure stops the command (exit 1) with git's own words (they
// name the untracked or changed files in the way) and, for a conflict, the files; the rebase is aborted, never
// half-done, and a branch left stale is never gone on with.
func rebaseIn(dir, base string) error {
	old, err := g(dir, "rev-parse", "HEAD")
	if err != nil {
		return exit.New(exit.Failed, "cannot read the HEAD of %s", dir)
	}
	old = strings.TrimSpace(old)
	_, err = g(dir, "rebase", "-q", base)
	if err == nil {
		return nil
	}
	said := err.Error()
	var ge *gitx.Error
	if errors.As(err, &ge) {
		said = ge.Stderr
	}
	files, _ := g(dir, "diff", "--name-only", "--diff-filter=U")
	g(dir, "rebase", "--abort")
	if now, _ := g(dir, "rev-parse", "HEAD"); strings.TrimSpace(now) != old {
		return exit.New(exit.Failed, "the rebase was aborted but %s is not at %s: look at it", dir, old)
	}
	if files = strings.TrimSpace(files); files != "" {
		return exit.New(exit.Refused, "the rebase onto %s conflicts, nothing changed; in:\n%s", base, files)
	}
	return exit.New(exit.Refused, "the rebase onto %s was refused, nothing changed; git said:\n%s", base, strings.TrimSpace(said))
}

// ffMain fast-forwards the main checkout to target (the lane, or origin/main). When it cannot (a commit landed on
// main while the lane was checked, or origin moved) and hasOrigin: fetch; when target is contained in origin/main,
// fast-forward to origin/main, or replay main's own commits onto it (rebaseIn: a refusal stops, loudly); else exit 3.
// Called with the merge lock still held.
func ffMain(repo, target string, hasOrigin bool) error {
	if _, err := g(repo, "merge", "-q", "--ff-only", target); err == nil {
		return nil
	}
	if hasOrigin {
		if _, err := gnet(repo, "fetch", "-q", "origin"); err != nil {
			return exit.New(exit.Failed, "git fetch failed")
		}
		if _, err := g(repo, "merge-base", "--is-ancestor", target, "origin/main"); err == nil {
			if _, err := g(repo, "merge", "-q", "--ff-only", "origin/main"); err == nil {
				return nil
			}
			fmt.Fprintf(os.Stderr, "lanex: main in %s holds commits of its own; replaying them onto origin/main\n", repo)
			return rebaseIn(repo, "origin/main")
		}
	}
	return exit.New(exit.Failed, "the main checkout could not fast-forward to %s", target)
}

// runCheck runs the lane's .lanex/check (when it is executable), its output on stderr; since, when not empty, is
// LANEX_CHECK_SINCE in its environment (a retry: the origin/main the last check passed on), else that is unset.
func runCheck(wt, since string) error {
	if !isExec(filepath.Join(wt, ".lanex", "check")) {
		return nil
	}
	cmd := exec.Command("./.lanex/check")
	cmd.Dir = wt
	cmd.Stdout = os.Stderr
	cmd.Stderr = os.Stderr
	for _, e := range os.Environ() {
		if !strings.HasPrefix(e, "LANEX_CHECK_SINCE=") {
			cmd.Env = append(cmd.Env, e)
		}
	}
	if since != "" {
		cmd.Env = append(cmd.Env, "LANEX_CHECK_SINCE="+since)
	}
	if err := cmd.Run(); err != nil {
		return exit.New(exit.Refused, ".lanex/check failed, nothing merged")
	}
	return nil
}

// MergeCmd is `lanex merge [<lane>] [--no-wait]` (commands.md): under the repo's merge lock, rebase the lane onto
// origin/main (no origin: main), run its .lanex/check, push it to main, fast-forward the main checkout; refused when
// either side is dirty. A conflict is aborted, never half-done, so main stays working for every host that follows
// it. A push refused because main moved meanwhile (a push that bypassed the lock) is rebased, checked again with
// LANEX_CHECK_SINCE and pushed, at most twice. Writes nothing on the board.
func MergeCmd(args []string, stdout io.Writer) error {
	lane, _, repo, opts, err := laneHere(args, "--no-wait")
	if err != nil {
		return err
	}
	wt := repo + "-" + lane
	if st, err := os.Stat(wt); err != nil || !st.IsDir() {
		return exit.New(exit.Failed, "lane %s: its worktree %s is missing", lane, wt)
	}
	if cur, _ := g(wt, "branch", "--show-current"); strings.TrimSpace(cur) != lane {
		return exit.New(exit.Refused, "%s is not on branch %s", wt, lane)
	}
	if files := dirty(wt); files != "" {
		return exit.New(exit.Refused, "the lane is dirty, commit or remove first:\n%s", files)
	}
	lock, err := takeLock(repo, "merge", lane, opts["--no-wait"] != "")
	if err != nil {
		return err
	}
	defer lock.release()
	cur, _ := g(repo, "branch", "--show-current")
	if cur = strings.TrimSpace(cur); cur != "main" {
		if cur == "" {
			cur = "a detached HEAD"
		}
		return exit.New(exit.Refused, "the main checkout %s is on '%s', not main", repo, cur)
	}
	if files := dirty(repo); files != "" {
		return exit.New(exit.Refused, "the main checkout %s is dirty:\n%s", repo, files)
	}
	base, hasOrigin := "main", false
	if _, err := g(repo, "remote", "get-url", "origin"); err == nil {
		hasOrigin = true
		base = "origin/main"
		if err := fetchOrigin(repo); err != nil {
			return err
		}
	}
	since := ""
	for tries := 1; ; tries++ {
		if err := rebaseIn(wt, base); err != nil {
			return err
		}
		if _, err := g(repo, "merge-base", "--is-ancestor", "refs/heads/"+lane, base); err == nil {
			if hasOrigin {
				if err := ffMain(repo, "origin/main", true); err != nil {
					return err
				}
			}
			fmt.Fprintf(os.Stderr, "lanex: nothing to merge, %s is on %s; the main checkout is at it\n", lane, base)
			return nil
		}
		if err := runCheck(wt, since); err != nil {
			return err
		}
		if !hasOrigin {
			break
		}
		// push first: refused when main moved meanwhile, and the main checkout is then left as it was
		if _, err := gnet(repo, "push", "-q", "origin", "refs/heads/"+lane+":refs/heads/main"); err == nil {
			break
		}
		refused := exit.New(exit.Refused, "the push of %s to main was refused (main moved?); run lanex merge again", lane)
		if tries > 2 {
			return refused
		}
		// a push from elsewhere that bypassed the lock: fetch, rebase, check again; a refusal for any other reason
		// (main did not move) is not retried
		prev, _ := g(repo, "rev-parse", "origin/main")
		since = strings.TrimSpace(prev)
		if err := fetchOrigin(repo); err != nil {
			return err
		}
		if now, _ := g(repo, "rev-parse", "origin/main"); strings.TrimSpace(now) == since {
			return refused
		}
		fmt.Fprintf(os.Stderr, "lanex: main moved during the check (a push that bypassed the lock); rebasing %s and checking again (retry %d of 2)\n", lane, tries)
	}
	// still under the lock (the deferred release): the main checkout is brought up before it is let go
	if err := ffMain(repo, "refs/heads/"+lane, hasOrigin); err != nil {
		return err
	}
	pushed := ""
	if hasOrigin {
		pushed = " and pushed"
	}
	fmt.Fprintf(os.Stderr, "lanex: %s merged into main%s; once the lane is done: cd %s && lanex close %s\n", lane, pushed, repo, lane)
	return nil
}

// PushCmd is `lanex push [main|HEAD] [--no-wait]` (commands.md): in a main checkout on main, a direct commit (a
// doc, a log entry) to origin under the merge lock, so it never lands in the middle of a lane's check: pull
// --rebase and push, at most two retries; no check run; refused when the checkout is dirty. Needs no board.
func PushCmd(args []string, stdout io.Writer) error {
	noWait := false
	for _, a := range args {
		switch {
		case a == "--no-wait":
			noWait = true
		case a == "main" || a == "HEAD":
		case strings.HasPrefix(a, "-"):
			return exit.New(exit.Usage, "unknown option %s", a)
		default:
			return exit.New(exit.Usage, "usage: lanex push [main|HEAD] [--no-wait] (main only, from its main checkout)")
		}
	}
	here, _ := os.Getwd()
	top, err := g(here, "rev-parse", "--show-toplevel")
	repo := strings.TrimSpace(top)
	if st, serr := os.Stat(filepath.Join(repo, ".git")); err != nil || serr != nil || !st.IsDir() {
		return exit.New(exit.Refused, "lanex push runs in a main checkout on main; %s is not one", here)
	}
	cur, _ := g(repo, "branch", "--show-current")
	if cur = strings.TrimSpace(cur); cur != "main" {
		if cur == "" {
			cur = "a detached HEAD"
		}
		return exit.New(exit.Refused, "the main checkout %s is on '%s', not main", repo, cur)
	}
	if files := dirty(repo); files != "" {
		return exit.New(exit.Refused, "the main checkout %s is dirty:\n%s", repo, files)
	}
	if _, err := g(repo, "remote", "get-url", "origin"); err != nil {
		return exit.New(exit.Refused, "%s has no origin; nothing to push", repo)
	}
	lane := os.Getenv("LANEX_LANE")
	if lane == "" {
		lane = "-"
	}
	lock, err := takeLock(repo, "push", lane, noWait)
	if err != nil {
		return err
	}
	defer lock.release()
	n := ""
	for tries := 1; ; tries++ {
		if _, err := gnet(repo, "fetch", "-q", "origin"); err != nil {
			return exit.New(exit.Failed, "git fetch failed")
		}
		if _, err := g(repo, "merge-base", "--is-ancestor", "main", "origin/main"); err == nil {
			if err := ffMain(repo, "origin/main", true); err != nil {
				return err
			}
			fmt.Fprintln(os.Stderr, "lanex: nothing to push, main is at origin/main")
			return nil
		}
		if err := rebaseIn(repo, "origin/main"); err != nil {
			return err
		}
		c, _ := g(repo, "rev-list", "--count", "origin/main..main")
		n = strings.TrimSpace(c)
		if _, err := gnet(repo, "push", "-q", "origin", "main:main"); err == nil {
			break
		}
		if tries > 2 {
			return exit.New(exit.Refused, "the push of main was refused (main moved?); run lanex push again")
		}
	}
	fmt.Fprintf(os.Stderr, "lanex: main pushed (%s commit(s))\n", n)
	return nil
}
