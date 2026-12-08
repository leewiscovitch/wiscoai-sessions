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

// SetPrimary is `lanex primary <name>` (commands.md): `primary` rewritten in one commit `primary - <name>`, pushed
// to the remote named, which takes writes from then on. The commit goes on this host's newest copy of the board,
// so commits the new primary lacks go with it. It is then pushed to every other remote too, the old primary first
// among them: a host that still reaches only the old one then reads the switch there and follows (format.md's
// write step 4). The old primary out of reach is a warning; `lanex doctor` brings it up later.
func (b *Board) SetPrimary(name string) error {
	if !b.hasRemote(name) {
		return exit.New(exit.Usage, "unknown remote '%s' (not in %s/remotes)", name, b.Home)
	}
	if a := author(); a != "-" {
		b.Author = a
	}
	// this host's newest copy: from the primary, or by the fallback when it is out of reach
	if _, _, err := b.Read(); err != nil {
		return err
	}
	old := b.Primary()
	ctx := context.Background()
	for attempt := 1; attempt <= Attempts; attempt++ {
		// what the new primary holds: an empty remote takes the board as it is
		empty, err := b.remoteEmpty(name)
		if err != nil {
			return exit.New(exit.Failed, "the remote %s is not reachable; nothing changed", name)
		}
		if !empty {
			if err := b.fetch(name); err != nil {
				return exit.New(exit.Failed, "the remote %s is not reachable; nothing changed", name)
			}
			if _, err := b.git(ctx, "merge-base", "--is-ancestor", "FETCH_HEAD", "HEAD"); err != nil {
				// the new primary has commits this copy lacks: newer (take it) or apart (the owner's, by doctor)
				if _, err := b.git(ctx, "merge-base", "--is-ancestor", "HEAD", "FETCH_HEAD"); err != nil {
					return exit.New(exit.Refused, "%s and this host's copy of the board are apart; run lanex doctor first", name)
				}
				if err := b.keep("FETCH_HEAD"); err != nil {
					return exit.New(exit.Failed, "%v", err)
				}
				if err := b.resetTo(FetchedRef); err != nil {
					return err
				}
			}
		}
		if b.Primary() == name {
			fmt.Fprintf(os.Stderr, "lanex: the primary is now %s\n", name)
			return nil
		}
		if err := os.WriteFile(filepath.Join(b.Dir, "primary"), []byte(name+"\n"), 0o644); err != nil {
			return exit.New(exit.Failed, "cannot write primary: %v", err)
		}
		if _, err := b.git(ctx, "add", "-A"); err != nil {
			return exit.New(exit.Failed, "%v", err)
		}
		if err := b.commit(ctx, "primary - "+name); err != nil {
			return err
		}
		pctx, cancel := context.WithTimeout(ctx, PushTimeout)
		out, err := b.git(pctx, "push", "--porcelain", name, "HEAD:refs/heads/main")
		cancel()
		if err == nil {
			b.keep("HEAD")
			b.pushTo(old)
			b.pushOthers(name, old)
			fmt.Fprintf(os.Stderr, "lanex: the primary is now %s\n", name)
			return nil
		}
		b.resetTo(FetchedRef)
		if !rejected(out) {
			return exit.New(exit.Failed, "the push to %s failed; nothing changed (%s)", name, strings.TrimSpace(out))
		}
		// someone wrote to it meanwhile: again from its newest
	}
	return exit.New(exit.Failed, "the board kept moving; nothing changed, try again")
}

// pushTo pushes this copy's main to one remote; a failure is a warning only.
func (b *Board) pushTo(name string) {
	if name == "" || !b.hasRemote(name) {
		return
	}
	ctx, cancel := context.WithTimeout(context.Background(), gitx.FetchTimeout)
	_, err := b.git(ctx, "push", "--quiet", name, "HEAD:refs/heads/main")
	cancel()
	if err != nil {
		fmt.Fprintf(os.Stderr, "lanex: warning: %s not updated\n", name)
	}
}

// remoteEmpty: the remote answers and has no main. Not reachable: an error.
func (b *Board) remoteEmpty(name string) (bool, error) {
	ctx, cancel := context.WithTimeout(context.Background(), gitx.FetchTimeout)
	defer cancel()
	out, err := b.git(ctx, "ls-remote", "--heads", name, "main")
	if err != nil {
		return false, err
	}
	return strings.TrimSpace(out) == "", nil
}

// follow is what a host does when its primary does not answer (commands.md "lanex primary"): another remote whose
// `primary` names itself, set in a commit this host has not seen, is the primary from then on; its board becomes
// the local copy. It returns that remote, or "" when none is. A commit already seen does not count: a remote
// that was the primary once and missed the switch back would otherwise be followed.
func (b *Board) follow(failed string) string {
	rs, _ := b.Remotes()
	ctx := context.Background()
	for _, r := range rs {
		if r.Name == failed || b.fetch(r.Name) != nil {
			continue
		}
		named, err := b.git(ctx, "show", "FETCH_HEAD:primary")
		if err != nil || strings.TrimSpace(named) != r.Name {
			continue
		}
		set, err := b.git(ctx, "log", "-1", "--format=%H", "FETCH_HEAD", "--", "primary")
		set = strings.TrimSpace(set)
		if err != nil || set == "" {
			continue
		}
		if _, err := b.git(ctx, "rev-parse", "--verify", "--quiet", FetchedRef); err == nil {
			if _, err := b.git(ctx, "merge-base", "--is-ancestor", set, FetchedRef); err == nil {
				continue // seen already: not news
			}
		}
		if b.keep("FETCH_HEAD") != nil || b.resetTo(FetchedRef) != nil {
			continue
		}
		fmt.Fprintf(os.Stderr, "lanex: %s does not answer; %s is the primary now, followed\n", failed, r.Name)
		return r.Name
	}
	return ""
}
