package board

import (
	"context"
	"fmt"
	"os"
	"path/filepath"
	"strings"

	"github.com/leewiscovitch/wiscoai-sessions/internal/exit"
	"github.com/leewiscovitch/wiscoai-sessions/internal/gitx"
)

// Setup is `lanex setup --remote <name> <url> [--primary]` (commands.md): the remote's line in
// $LANEX_HOME/remotes (the same name again replaces its URL), the board cloned from it when this host has none,
// or made there when the remote is empty and primary is set. It returns the line to print.
func Setup(home, name, url string, primary bool) (string, error) {
	if !NameRE.MatchString(name) {
		return "", exit.New(exit.Usage, "bad remote name '%s'", name)
	}
	b := &Board{Home: home, Dir: filepath.Join(home, "board"), Host: Host(), Author: author()}
	if err := b.takeLock(); err != nil {
		return "", err
	}
	defer b.Close()
	rs, err := ReadRemotes(home)
	if err != nil {
		return "", err
	}
	if _, err := os.Stat(filepath.Join(b.Dir, ".git")); err == nil {
		// a board is there: only the remote's line, and the check that --primary agrees with it
		if primary && b.Primary() != name {
			return "", exit.New(exit.Refused, "the primary is %s; change it with lanex primary", b.Primary())
		}
		if err := WriteRemotes(home, withRemote(rs, name, url)); err != nil {
			return "", exit.New(exit.Failed, "cannot write %s/remotes: %v", home, err)
		}
		if err := b.syncRemotes(context.Background()); err != nil {
			return "", err
		}
		return done(b), nil
	}
	ctx, cancel := context.WithTimeout(context.Background(), gitx.FetchTimeout)
	heads, err := gitx.Run(ctx, home, "ls-remote", "--heads", url, "main")
	cancel()
	if err != nil {
		return "", exit.New(exit.Failed, "the remote %s (%s) is not reachable", name, url)
	}
	empty := strings.TrimSpace(heads) == ""
	if empty && !primary {
		return "", exit.New(exit.Refused, "%s holds no board; make one there with lanex setup --remote %s <URL> --primary", name, name)
	}
	if err := WriteRemotes(home, withRemote(rs, name, url)); err != nil {
		return "", exit.New(exit.Failed, "cannot write %s/remotes: %v", home, err)
	}
	if err := b.initClone(); err != nil {
		return "", err
	}
	if empty {
		err = b.makeBoard(name)
	} else {
		err = b.cloneFrom(name)
	}
	if err != nil {
		os.RemoveAll(b.Dir)
		return "", err
	}
	return done(b), nil
}

func done(b *Board) string {
	return fmt.Sprintf("board at %s, primary %s", b.Dir, b.Primary())
}

// author: the calling lane when one is given, else "-" (setup needs none).
func author() string {
	if l := os.Getenv("LANEX_LANE"); NameRE.MatchString(l) {
		return l
	}
	return "-"
}

func withRemote(rs []Remote, name, url string) []Remote {
	for i := range rs {
		if rs[i].Name == name {
			rs[i].URL = url
			return rs
		}
	}
	return append(rs, Remote{Name: name, URL: url})
}

func (b *Board) initClone() error {
	if err := os.MkdirAll(b.Dir, 0o755); err != nil {
		return exit.New(exit.Failed, "cannot make %s: %v", b.Dir, err)
	}
	if _, err := b.git(context.Background(), "init", "--quiet", "-b", "main"); err != nil {
		return exit.New(exit.Failed, "%v", err)
	}
	return b.syncRemotes(context.Background())
}

// cloneFrom takes the remote's main as the local copy.
func (b *Board) cloneFrom(name string) error {
	if err := b.fetchAndKeep(name); err != nil {
		return exit.New(exit.Failed, "the remote %s is not reachable", name)
	}
	if err := b.resetTo(FetchedRef); err != nil {
		return err
	}
	return b.checkFormat()
}

// makeBoard writes a new board (format 1, primary the name, an empty things) and pushes it, subject "setup -".
func (b *Board) makeBoard(name string) error {
	files := map[string]string{"format": fmt.Sprintf("%d\n", Format), "primary": name + "\n", "things": ""}
	for f, text := range files {
		if err := os.WriteFile(filepath.Join(b.Dir, f), []byte(text), 0o644); err != nil {
			return exit.New(exit.Failed, "cannot write %s: %v", f, err)
		}
	}
	ctx := context.Background()
	if _, err := b.git(ctx, "add", "-A"); err != nil {
		return exit.New(exit.Failed, "%v", err)
	}
	if err := b.commit(ctx, "setup -"); err != nil {
		return err
	}
	pctx, cancel := context.WithTimeout(ctx, gitx.FetchTimeout)
	defer cancel()
	if _, err := b.git(pctx, "push", "--quiet", name, "HEAD:refs/heads/main"); err != nil {
		return exit.New(exit.Failed, "the push of the new board to %s failed: %v", name, err)
	}
	return b.keep("HEAD")
}
