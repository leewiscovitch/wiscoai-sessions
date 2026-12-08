package lanes

import (
	"context"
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

// MergeCmd is `lanex merge [<lane>]` (commands.md): rebase the lane onto origin/main (no origin: main), run its
// .lanex/check, push it to main, fast-forward the main checkout; refused when either side is dirty. A conflict is
// aborted, never half-done, so main stays working for every host that follows it. Writes nothing on the board.
func MergeCmd(args []string, stdout io.Writer) error {
	lane, _, repo, _, err := laneHere(args)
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
		if _, err := gnet(repo, "fetch", "-q", "origin"); err != nil {
			return exit.New(exit.Failed, "git fetch failed")
		}
		base = "origin/main"
		// main must not hold commits origin lacks: the lane, rebased onto origin/main, would leave them out
		if _, err := g(repo, "merge-base", "--is-ancestor", "main", "origin/main"); err != nil {
			return exit.New(exit.Refused, "main in %s has unpushed commits; push or drop them first", repo)
		}
	}
	old, err := g(wt, "rev-parse", "HEAD")
	if err != nil {
		return exit.New(exit.Failed, "cannot read the lane's HEAD")
	}
	old = strings.TrimSpace(old)
	if _, err := g(wt, "rebase", "-q", base); err != nil {
		files, _ := g(wt, "diff", "--name-only", "--diff-filter=U")
		g(wt, "rebase", "--abort")
		if now, _ := g(wt, "rev-parse", "HEAD"); strings.TrimSpace(now) != old {
			return exit.New(exit.Failed, "the rebase was aborted but the lane is not at %s: look at %s", old, wt)
		}
		files = strings.TrimSpace(files)
		if files == "" {
			files = "-"
		}
		return exit.New(exit.Refused, "the rebase onto %s conflicts, nothing changed; in:\n%s", base, files)
	}
	if _, err := g(repo, "merge-base", "--is-ancestor", "refs/heads/"+lane, base); err == nil {
		if hasOrigin {
			if _, err := g(repo, "merge", "-q", "--ff-only", "origin/main"); err != nil {
				return exit.New(exit.Failed, "the main checkout could not fast-forward to origin/main")
			}
		}
		fmt.Fprintf(os.Stderr, "lanex: nothing to merge, %s is on %s; the main checkout is at it\n", lane, base)
		return nil
	}
	if check := filepath.Join(wt, ".lanex", "check"); isExec(check) {
		cmd := exec.Command("./.lanex/check")
		cmd.Dir = wt
		cmd.Stdout = os.Stderr
		cmd.Stderr = os.Stderr
		if err := cmd.Run(); err != nil {
			return exit.New(exit.Refused, ".lanex/check failed, nothing merged")
		}
	}
	if hasOrigin {
		// push first: refused when main moved meanwhile, and the main checkout is then left as it was
		if _, err := gnet(repo, "push", "-q", "origin", "refs/heads/"+lane+":refs/heads/main"); err != nil {
			return exit.New(exit.Refused, "the push of %s to main was refused (main moved?); run lanex merge again", lane)
		}
	}
	if _, err := g(repo, "merge", "-q", "--ff-only", "refs/heads/"+lane); err != nil {
		return exit.New(exit.Failed, "the main checkout could not fast-forward to %s", lane)
	}
	pushed := ""
	if hasOrigin {
		pushed = " and pushed"
	}
	fmt.Fprintf(os.Stderr, "lanex: %s merged into main%s; once the lane is done: cd %s && lanex close %s\n", lane, pushed, repo, lane)
	return nil
}
