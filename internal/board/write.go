package board

import (
	"context"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"strings"
	"time"

	"github.com/leewiscovitch/wiscoai-sessions/internal/exit"
	"github.com/leewiscovitch/wiscoai-sessions/internal/gitx"
)

// Attempts is how many times the write step tries before "the board kept moving".
const Attempts = 5

// Write is format.md's write step: fetch the primary, check and change the files (step), one commit, push to the
// primary, redone from the fetch when the push is refused because the primary moved. step works on the clone's
// tree; an error from it ends the write with nothing committed and no retry (ErrRefused or an *exit.Error with
// code 1: exit 1). The commit's subject is subject; its author b.Author at b.Host, at the clock's time.
//
// The seam LANEX_BEFORE_PUSH (a shell command) runs once, before the first push, with LANEX_BEFORE_PUSH removed
// from its environment: a test puts another host's write there to make the push lose the race.
func (b *Board) Write(subject string, step func(tree string) error) error {
	return b.WriteAs(func(tree string) (string, error) { return subject, step(tree) })
}

// WriteAs is Write for a step that names the commit's subject itself (claim --any: the thing it found).
func (b *Board) WriteAs(step func(tree string) (subject string, err error)) (err error) {
	b.flush()
	b.housekeep()
	ctx := context.Background()
	if err := b.syncRemotes(ctx); err != nil {
		return err
	}
	// Whatever ends this write but a push that landed, the clone goes back to the board as last fetched: no
	// commit or file of a write that failed is left to show in a read or to go out with the next push.
	done := false
	defer func() {
		if !done {
			b.resetTo(FetchedRef)
		}
	}()
	beforePush := os.Getenv("LANEX_BEFORE_PUSH")
	switches := 0
	for attempt := 1; attempt <= Attempts; {
		primary := b.Primary()
		if primary == "" || !b.hasRemote(primary) {
			return exit.New(exit.Failed, "the board's primary '%s' is not in %s/remotes; nothing written", primary, b.Home)
		}
		// 3: fetch; out of reach, nothing is written (never a commit against a copy)
		if err := b.fetchAndKeep(primary); err != nil {
			// the owner may have moved the primary meanwhile (commands.md "lanex primary"): followed, again at 2
			if b.follow(primary) != "" {
				if switches++; switches > Attempts {
					return exit.New(exit.Failed, "the board's primary keeps changing; nothing written")
				}
				continue
			}
			return exit.New(exit.Failed, "the board's primary %s is not reachable; nothing written", primary)
		}
		// 4: the fetched board; it may name another primary
		if err := b.resetTo(FetchedRef); err != nil {
			return err
		}
		if now := b.Primary(); now != primary {
			if switches++; switches > Attempts {
				return exit.New(exit.Failed, "the board's primary keeps changing; nothing written")
			}
			continue
		}
		if err := b.checkFormat(); err != nil {
			return err
		}
		// 5, 6: check and change
		subject, err := step(b.Dir)
		if err != nil {
			if errors.Is(err, ErrRefused) {
				var e *exit.Error
				if errors.As(err, &e) {
					return e
				}
				return &exit.Error{Code: exit.Refused, Msg: strings.TrimSuffix(err.Error(), ": "+ErrRefused.Error())}
			}
			return err
		}
		if _, err := b.git(ctx, "add", "-A"); err != nil {
			return exit.New(exit.Failed, "%v", err)
		}
		st, err := b.git(ctx, "status", "--porcelain")
		if err != nil {
			return exit.New(exit.Failed, "%v", err)
		}
		if strings.TrimSpace(st) == "" {
			done = true
			return nil // nothing changed: no commit, done
		}
		if err := b.commit(ctx, subject); err != nil {
			return err
		}
		mine, err := b.git(ctx, "rev-parse", "HEAD")
		if err != nil {
			return exit.New(exit.Failed, "%v", err)
		}
		mine = strings.TrimSpace(mine)
		if beforePush != "" {
			runSeam(beforePush)
			beforePush = ""
		}
		// 7: push
		pctx, cancel := context.WithTimeout(ctx, PushTimeout)
		out, err := b.git(pctx, "push", "--porcelain", primary, "HEAD:refs/heads/main")
		cancel()
		if err == nil {
			b.keep(mine)
			done = true
			b.pushOthers(primary) // 9
			return nil
		}
		// 8: refused because the primary moved: again from the fetch
		if rejected(out) {
			attempt++
			continue
		}
		// The primary refused the ref outright (a hook, permissions): nothing was written
		if refusedOutright(out) {
			return exit.New(exit.Failed, "the push to the board's primary %s was refused; nothing written (%s)", primary, strings.TrimSpace(out))
		}
		// Any other failure, a timeout above all: the receiving side may still take the commit after this side
		// gave up (killing git does not stop it). The primary is asked again for LandWait: landed is done;
		// otherwise it is said as it is
		if b.landed(primary, mine) {
			b.keep(mine)
			b.resetTo(FetchedRef)
			done = true
			b.pushOthers(primary)
			return nil
		}
		return exit.New(exit.Failed, "the push to the board's primary %s did not finish; it may still be written: lanex list shows (%v)", primary, err)
	}
	return exit.New(exit.Failed, "the board kept moving; nothing written, try again")
}

// PushTimeout bounds a push to the primary.
const PushTimeout = 10 * time.Second

// FetchedRef is the board as last fetched (or pushed) by this host: what a failed write goes back to and what a
// read with no remote in reach shows.
const FetchedRef = "refs/lanex/fetched"

// fetchAndKeep fetches the remote's main and records it as FetchedRef.
func (b *Board) fetchAndKeep(name string) error {
	if err := b.fetch(name); err != nil {
		return err
	}
	return b.keep("FETCH_HEAD")
}

// keep records a commit as FetchedRef.
func (b *Board) keep(rev string) error {
	_, err := b.git(context.Background(), "update-ref", FetchedRef, rev)
	return err
}

// LandWait is how long a push that did not finish is watched for its commit to reach the primary.
const LandWait = 15 * time.Second

// landed: the commit reaches the primary's main within LandWait (asked once a second).
func (b *Board) landed(primary, commit string) bool {
	deadline := time.Now().Add(LandWait)
	if !b.Deadline.IsZero() && b.Deadline.Before(deadline) {
		deadline = b.Deadline
	}
	for {
		if b.fetch(primary) == nil {
			if _, err := b.git(context.Background(), "merge-base", "--is-ancestor", commit, "FETCH_HEAD"); err == nil {
				return true
			}
		}
		if time.Now().Add(time.Second).After(deadline) {
			return false
		}
		time.Sleep(time.Second)
	}
}

// refusedOutright: git push --porcelain's output has the ref refused by the primary itself ("!" line).
func refusedOutright(out string) bool {
	for _, line := range strings.Split(out, "\n") {
		if strings.HasPrefix(line, "!") {
			return true
		}
	}
	return false
}

// rejected: git push --porcelain's output says the ref was refused because the primary's main moved: not a
// fast-forward ("[rejected]"), or another push updating it at the same moment (the remote's ref lock: "[remote
// rejected]" with "incorrect old value", "cannot lock ref", "failed to update ref"). Any other refusal (a
// remote's hook, permissions) is not retried.
func rejected(out string) bool {
	for _, line := range strings.Split(out, "\n") {
		if !strings.HasPrefix(line, "!") {
			continue
		}
		if strings.Contains(line, "[rejected]") {
			return true
		}
		if strings.Contains(line, "[remote rejected]") {
			for _, why := range []string{"incorrect old value", "cannot lock ref", "failed to update ref"} {
				if strings.Contains(line, why) {
					return true
				}
			}
		}
	}
	return false
}

// commit makes the one commit, the author and committer the calling lane at this host, at the clock's time.
func (b *Board) commit(ctx context.Context, subject string) error {
	env, err := b.commitEnv()
	if err != nil {
		return err
	}
	if _, err := b.gitEnv(ctx, env, "commit", "--quiet", "--no-verify", "-m", subject); err != nil {
		return exit.New(exit.Failed, "%v", err)
	}
	return nil
}

// commitEnv is the environment that makes a commit's author and committer the calling lane at this host, at the
// clock's time (a commit and doctor's merge).
func (b *Board) commitEnv() ([]string, error) {
	now, err := Now()
	if err != nil {
		return nil, err
	}
	name := b.Author
	if name == "" {
		name = "-"
	}
	email := fmt.Sprintf("%s@%s", name, b.Host)
	date := Stamp(now)
	env := []string{
		"GIT_AUTHOR_NAME=" + name, "GIT_AUTHOR_EMAIL=" + email, "GIT_AUTHOR_DATE=" + date,
		"GIT_COMMITTER_NAME=" + name, "GIT_COMMITTER_EMAIL=" + email, "GIT_COMMITTER_DATE=" + date,
	}
	return env, nil
}

// pushOthers brings every remote but those named (the primary) up to this copy's main; a failure is a warning.
func (b *Board) pushOthers(skip ...string) {
	rs, _ := b.Remotes()
next:
	for _, r := range rs {
		for _, s := range skip {
			if r.Name == s {
				continue next
			}
		}
		ctx, cancel := context.WithTimeout(context.Background(), gitx.FetchTimeout)
		_, err := b.git(ctx, "push", "--quiet", r.Name, "HEAD:refs/heads/main")
		cancel()
		if err != nil {
			fmt.Fprintf(os.Stderr, "lanex: warning: %s not updated\n", r.Name)
		}
	}
}

func (b *Board) hasRemote(name string) bool {
	rs, _ := b.Remotes()
	for _, r := range rs {
		if r.Name == name {
			return true
		}
	}
	return false
}

// runSeam runs the test seam's command, its output to stderr, its exit ignored.
func runSeam(command string) {
	cmd := exec.Command("sh", "-c", command)
	var env []string
	for _, e := range os.Environ() {
		if !strings.HasPrefix(e, "LANEX_BEFORE_PUSH=") {
			env = append(env, e)
		}
	}
	cmd.Env = env
	cmd.Stdout = os.Stderr
	cmd.Stderr = os.Stderr
	_ = cmd.Run()
}
