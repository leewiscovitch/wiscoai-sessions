// Package board is the host's clone of the board (format.md): $LANEX_HOME, its remotes, the local lock, reading
// with the fallback when the primary is out of reach, and (write.go) the write step.
package board

import (
	"bufio"
	"context"
	"errors"
	"fmt"
	"io/fs"
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"syscall"
	"time"

	"github.com/leewiscovitch/wiscoai-sessions/internal/exit"
	"github.com/leewiscovitch/wiscoai-sessions/internal/gitx"
)

// Format is the board's format this binary reads and writes (the file `format`).
const Format = 1

// LockWait is how long a command waits for the local lock before it gives up.
const LockWait = 30 * time.Second

// NameRE is what every name matches: lanes, things, pools, remotes, hosts.
var NameRE = regexp.MustCompile(`^[a-z0-9][a-z0-9-]*$`)

// ErrRefused, returned by a write's step (wrapped or as is), means: exit 1, nothing written, no retry.
var ErrRefused = errors.New("refused")

// Remote is a line of $LANEX_HOME/remotes.
type Remote struct{ Name, URL string }

// Board is an opened clone, its lock held until Close.
type Board struct {
	Home   string // $LANEX_HOME
	Dir    string // the clone: $LANEX_HOME/board
	Host   string // this host's name
	Author string // the calling lane, the commits' author ("-": none)
	// Deadline, when set, bounds everything the board does: every git call, the lock's wait, the watch of a push
	// (a hook's whole run has 2 s, hooks.md)
	Deadline time.Time
	lock     *os.File
	flushing bool
}

// FlushPending sends $LANEX_HOME/pending (set by the hook package; called by Read and Write before their own
// work, never inside a flush).
var FlushPending func(b *Board)

// Housekeep is a writing command's housekeeping on its own host (format.md: lanes found lost; set by the beat
// package). Write runs it after the pending writes, never inside itself, never under a hook's deadline.
var Housekeep func(b *Board)

// housekeep runs Housekeep once, not from inside itself or a flush.
func (b *Board) housekeep() {
	if Housekeep == nil || b.flushing || !b.Deadline.IsZero() {
		return
	}
	b.flushing = true
	defer func() { b.flushing = false }()
	Housekeep(b)
}

// flush runs FlushPending once, not from inside itself.
func (b *Board) flush() {
	if FlushPending == nil || b.flushing {
		return
	}
	b.flushing = true
	defer func() { b.flushing = false }()
	FlushPending(b)
}

// HomeDir is $LANEX_HOME, else ~/.local/state/lanex.
func HomeDir() string {
	if h := os.Getenv("LANEX_HOME"); h != "" {
		return h
	}
	home, _ := os.UserHomeDir()
	return filepath.Join(home, ".local", "state", "lanex")
}

// Host is $LANEX_HOST, else the machine's short host name in lower case.
func Host() string {
	if h := os.Getenv("LANEX_HOST"); h != "" {
		return h
	}
	h, _ := os.Hostname()
	h, _, _ = strings.Cut(h, ".")
	return strings.ToLower(h)
}

// BootID is this host's boot id: $LANEX_BOOT_ID, else the kernel's (format.md, "The beat").
func BootID() string {
	if id := os.Getenv("LANEX_BOOT_ID"); id != "" {
		return id
	}
	data, _ := os.ReadFile("/proc/sys/kernel/random/boot_id")
	return strings.TrimSpace(string(data))
}

// Now is the clock: $LANEX_NOW (RFC 3339) when set, in UTC, to the second.
func Now() (time.Time, error) {
	if s := os.Getenv("LANEX_NOW"); s != "" {
		t, err := time.Parse(time.RFC3339, s)
		if err != nil {
			return time.Time{}, exit.New(exit.Usage, "bad LANEX_NOW '%s' (RFC 3339)", s)
		}
		return t.UTC().Truncate(time.Second), nil
	}
	return time.Now().UTC().Truncate(time.Second), nil
}

// Stamp writes a time as the board does: 2026-12-07T21:32:26Z.
func Stamp(t time.Time) string { return t.UTC().Format("2006-01-02T15:04:05Z") }

// Open opens the host's clone and takes the local lock. No clone: exit 3, run lanex setup.
func Open(home string) (*Board, error) { return OpenUntil(home, time.Time{}) }

// OpenUntil is Open with a deadline for everything the board does (zero: none).
func OpenUntil(home string, deadline time.Time) (*Board, error) {
	dir := filepath.Join(home, "board")
	if _, err := os.Stat(filepath.Join(dir, ".git")); err != nil {
		return nil, exit.New(exit.Failed, "no board in %s; run lanex setup", home)
	}
	b := &Board{Home: home, Dir: dir, Host: Host(), Author: "-", Deadline: deadline}
	if err := b.takeLock(); err != nil {
		return nil, err
	}
	return b, nil
}

// Close lets the lock go.
func (b *Board) Close() {
	if b.lock != nil {
		b.lock.Close()
		b.lock = nil
	}
}

// takeLock locks $LANEX_HOME/lock (flock), waiting up to LockWait: two sessions of one host share the clone.
func (b *Board) takeLock() error {
	if err := os.MkdirAll(b.Home, 0o755); err != nil {
		return exit.New(exit.Failed, "cannot make %s: %v", b.Home, err)
	}
	f, err := os.OpenFile(filepath.Join(b.Home, "lock"), os.O_CREATE|os.O_RDWR, 0o644)
	if err != nil {
		return exit.New(exit.Failed, "cannot open %s/lock: %v", b.Home, err)
	}
	deadline := time.Now().Add(LockWait)
	if !b.Deadline.IsZero() && b.Deadline.Before(deadline) {
		deadline = b.Deadline
	}
	for {
		err = syscall.Flock(int(f.Fd()), syscall.LOCK_EX|syscall.LOCK_NB)
		if err == nil {
			b.lock = f
			return nil
		}
		if !errors.Is(err, syscall.EWOULDBLOCK) || time.Now().After(deadline) {
			f.Close()
			return exit.New(exit.Failed, "the board on this host is busy (%s/lock); try again", b.Home)
		}
		time.Sleep(50 * time.Millisecond)
	}
}

// Remotes reads $LANEX_HOME/remotes: "<name> <URL>" per line, in the order reads fall back.
func (b *Board) Remotes() ([]Remote, error) { return ReadRemotes(b.Home) }

// ReadRemotes reads the remotes of a home; a missing file is none.
func ReadRemotes(home string) ([]Remote, error) {
	f, err := os.Open(filepath.Join(home, "remotes"))
	if errors.Is(err, fs.ErrNotExist) {
		return nil, nil
	}
	if err != nil {
		return nil, exit.New(exit.Failed, "cannot read %s/remotes: %v", home, err)
	}
	defer f.Close()
	var rs []Remote
	sc := bufio.NewScanner(f)
	for sc.Scan() {
		fields := strings.Fields(sc.Text())
		if len(fields) >= 2 {
			rs = append(rs, Remote{Name: fields[0], URL: fields[1]})
		}
	}
	return rs, sc.Err()
}

// WriteRemotes writes the remotes file atomically.
func WriteRemotes(home string, rs []Remote) error {
	var sb strings.Builder
	for _, r := range rs {
		fmt.Fprintf(&sb, "%s %s\n", r.Name, r.URL)
	}
	tmp := filepath.Join(home, ".remotes.new")
	if err := os.WriteFile(tmp, []byte(sb.String()), 0o644); err != nil {
		return err
	}
	return os.Rename(tmp, filepath.Join(home, "remotes"))
}

// syncRemotes makes the clone's git remotes match the remotes file.
func (b *Board) syncRemotes(ctx context.Context) error {
	rs, err := b.Remotes()
	if err != nil {
		return err
	}
	have, _ := b.git(ctx, "remote")
	known := map[string]bool{}
	for _, n := range strings.Fields(have) {
		known[n] = true
	}
	for _, r := range rs {
		if known[r.Name] {
			url, _ := b.git(ctx, "remote", "get-url", r.Name)
			if strings.TrimSpace(url) == r.URL {
				continue
			}
			_, err = b.git(ctx, "remote", "set-url", r.Name, r.URL)
		} else {
			_, err = b.git(ctx, "remote", "add", r.Name, r.URL)
		}
		if err != nil {
			return exit.New(exit.Failed, "%v", err)
		}
	}
	return nil
}

// git runs git in the clone.
func (b *Board) git(ctx context.Context, args ...string) (string, error) {
	return b.gitEnv(ctx, nil, args...)
}

// gitEnv runs git in the clone with extra environment lines, inside the board's deadline.
func (b *Board) gitEnv(ctx context.Context, env []string, args ...string) (string, error) {
	if !b.Deadline.IsZero() {
		var cancel context.CancelFunc
		ctx, cancel = context.WithDeadline(ctx, b.Deadline)
		defer cancel()
	}
	return gitx.RunEnv(ctx, b.Dir, env, args...)
}

// gitStdin runs git in the clone with a text on its stdin.
func (b *Board) gitStdin(stdin string, args ...string) (string, error) {
	ctx := context.Background()
	if !b.Deadline.IsZero() {
		var cancel context.CancelFunc
		ctx, cancel = context.WithDeadline(ctx, b.Deadline)
		defer cancel()
	}
	return gitx.RunIn(ctx, b.Dir, nil, stdin, args...)
}

// fetch fetches the remote's main under the fetch timeout.
func (b *Board) fetch(name string) error {
	ctx, cancel := context.WithTimeout(context.Background(), gitx.FetchTimeout)
	defer cancel()
	_, err := b.git(ctx, "fetch", "--quiet", "--no-tags", name, "main")
	return err
}

// resetTo puts the clone at the commit (FetchedRef, FETCH_HEAD), nothing else left in it.
func (b *Board) resetTo(rev string) error {
	ctx := context.Background()
	// clean first: an untracked file left by a write that died must never stop the checkout
	b.git(ctx, "reset", "--quiet", "--hard")
	b.git(ctx, "clean", "--quiet", "-fdx")
	if _, err := b.git(ctx, "checkout", "--quiet", "-f", "-B", "main", rev); err != nil {
		return exit.New(exit.Failed, "%v", err)
	}
	if _, err := b.git(ctx, "clean", "--quiet", "-fdx"); err != nil {
		return exit.New(exit.Failed, "%v", err)
	}
	return nil
}

// Primary is the remote the local copy names in `primary`.
func (b *Board) Primary() string {
	data, _ := os.ReadFile(filepath.Join(b.Dir, "primary"))
	return strings.TrimSpace(string(data))
}

// checkFormat refuses a board of a newer format than this binary's.
func (b *Board) checkFormat() error {
	data, err := os.ReadFile(filepath.Join(b.Dir, "format"))
	if err != nil {
		return exit.New(exit.Failed, "the board has no file format: %v", err)
	}
	var n int
	if _, err := fmt.Sscanf(strings.TrimSpace(string(data)), "%d", &n); err != nil {
		return exit.New(exit.Failed, "the board's format '%s' is not a number", strings.TrimSpace(string(data)))
	}
	if n > Format {
		return exit.New(exit.Failed, "the board is format %d, this lanex reads format %d; update lanex", n, Format)
	}
	return nil
}

// Read brings the clone up to the primary's main; when the primary does not answer, up to the first other remote
// that does, else leaves the local copy. stale is true unless the primary answered; asOf is then the newest
// commit's time in what is shown. A board of a newer format: exit 3.
func (b *Board) Read() (stale bool, asOf time.Time, err error) {
	b.flush()
	ctx := context.Background()
	if err := b.syncRemotes(ctx); err != nil {
		return false, time.Time{}, err
	}
	rs, err := b.Remotes()
	if err != nil {
		return false, time.Time{}, err
	}
	primary := b.Primary()
	order := []string{primary}
	for _, r := range rs {
		if r.Name != primary {
			order = append(order, r.Name)
		}
	}
	stale = true
	for i, name := range order {
		if name == "" {
			continue
		}
		if b.fetchAndKeep(name) != nil {
			// the primary does not answer: one that moved is followed, and is not a stale read
			if i == 0 {
				if f := b.follow(name); f != "" {
					b.fetchBeats(f)
					stale = false
					break
				}
			}
			continue
		}
		if err := b.resetTo(FetchedRef); err != nil {
			return false, time.Time{}, err
		}
		b.fetchBeats(name)
		stale = i > 0
		break
	}
	if stale {
		// no remote answered: the board as last fetched, never a commit of a write that did not land
		if _, err := b.git(ctx, "rev-parse", "--verify", "--quiet", FetchedRef); err == nil {
			if err := b.resetTo(FetchedRef); err != nil {
				return false, time.Time{}, err
			}
		}
		out, err := b.git(ctx, "log", "-1", "--format=%cI")
		if err == nil {
			asOf, _ = time.Parse(time.RFC3339, strings.TrimSpace(out))
		}
	}
	return stale, asOf, b.checkFormat()
}

// Refresh brings the clone to the primary's main, no fallback (a write's housekeeping reads what is there now).
func (b *Board) Refresh() error {
	if err := b.syncRemotes(context.Background()); err != nil {
		return err
	}
	if err := b.fetchAndKeep(b.Primary()); err != nil {
		if b.follow(b.Primary()) != "" {
			return nil
		}
		return err
	}
	return b.resetTo(FetchedRef)
}

// StaleLine is the first line of a read's output when the primary did not answer.
func StaleLine(asOf time.Time) string {
	return fmt.Sprintf("board as of %s: primary not reachable", Stamp(asOf))
}
