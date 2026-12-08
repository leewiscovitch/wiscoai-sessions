package board

import (
	"bufio"
	"context"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"time"

	"github.com/leewiscovitch/wiscoai-sessions/internal/exit"
	"github.com/leewiscovitch/wiscoai-sessions/internal/gitx"
	"github.com/leewiscovitch/wiscoai-sessions/internal/kv"
)

// remoteState is one remote as doctor found it.
type remoteState struct {
	name, ref, commit, at, status string
	reachable, empty              bool
	ahead                         int // commits it has that the primary lacks
}

// Doctor is `lanex doctor` (commands.md): every remote's main compared with the primary's, one line each; remotes
// only behind are brought up to date; one with commits the primary lacks is merged in (commit `doctor -`) when the
// two sides changed different files since they parted, and the result pushed to all. The same file changed on both
// sides changes nothing: each is printed for the owner, who mends by hand (format.md "Mending by hand"). Then this
// host's own checks: repos paths, pending writes. Any finding is exit 1; the primary out of reach exit 3.
func (b *Board) Doctor(stdout io.Writer) error {
	ctx := context.Background()
	if a := author(); a != "-" {
		b.Author = a
	}
	if err := b.syncRemotes(ctx); err != nil {
		return err
	}
	rs, err := b.Remotes()
	if err != nil {
		return err
	}
	primary := b.Primary()
	// the primary as the primary itself says (it may have been switched since this copy was read)
	if s := b.doctorFetch(primary); s.reachable && s.commit != "" {
		if named, err := b.git(ctx, "show", s.ref+":primary"); err == nil {
			if n := strings.TrimSpace(named); n != "" && n != primary && b.hasRemote(n) {
				primary = n
			}
		}
	}
	if !b.hasRemote(primary) {
		return exit.New(exit.Failed, "the board's primary '%s' is not in %s/remotes", primary, b.Home)
	}
	// the primary first, then the others in the file's order
	order := []Remote{{Name: primary}}
	for _, r := range rs {
		if r.Name != primary {
			order = append(order, r)
		}
	}
	states := make([]*remoteState, 0, len(order))
	for _, r := range order {
		states = append(states, b.doctorFetch(r.Name))
	}
	p := states[0]
	if !p.reachable || p.empty {
		fmt.Fprintf(stdout, "%s  -  -  not reachable\n", p.name)
		return exit.New(exit.Failed, "the board's primary %s is not reachable; nothing changed", primary)
	}
	p.status = "primary"
	findings := 0
	for _, s := range states[1:] {
		switch {
		case !s.reachable:
			s.status = "not reachable"
			findings++
		case s.empty:
			s.status = "empty"
		case s.commit == p.commit:
			s.status = "same"
		case b.isAncestor(s.ref, p.ref):
			s.status = fmt.Sprintf("behind %d", b.count(s.ref, p.ref))
		case b.isAncestor(p.ref, s.ref):
			s.ahead = b.count(p.ref, s.ref)
			s.status = fmt.Sprintf("ahead %d", s.ahead)
		default:
			s.ahead = b.count(p.ref, s.ref)
			s.status = "apart"
		}
	}
	for _, s := range states {
		if s.status == "not reachable" {
			fmt.Fprintf(stdout, "%s  -  -  not reachable\n", s.name)
			continue
		}
		if s.empty {
			fmt.Fprintf(stdout, "%s  -  -  %s\n", s.name, s.status)
			continue
		}
		fmt.Fprintf(stdout, "%s  %s  %s  %s\n", s.name, s.commit[:7], s.at, s.status)
	}
	// a board newer than this binary: nothing is merged by a lanex that cannot read it
	if data, err := b.git(ctx, "show", p.ref+":format"); err == nil {
		var n int
		fmt.Sscanf(strings.TrimSpace(data), "%d", &n)
		if n > Format {
			return exit.New(exit.Refused, "the board is format %d, this lanex reads format %d; update lanex", n, Format)
		}
	}
	// the same file changed on both sides: said, nothing changed
	conflicts := 0
	for _, s := range states[1:] {
		if s.ahead == 0 {
			continue
		}
		base, err := b.git(ctx, "merge-base", p.ref, s.ref)
		if err != nil {
			fmt.Fprintf(os.Stderr, "lanex: %s and %s share no history\n", primary, s.name)
			conflicts++
			continue
		}
		base = strings.TrimSpace(base)
		mine, theirs := b.changed(base, p.ref), b.changed(base, s.ref)
		files := make([]string, 0, len(theirs))
		for f := range theirs {
			files = append(files, f)
		}
		sort.Strings(files)
		for _, f := range files {
			if mine[f] {
				fmt.Fprintf(os.Stderr, "lanex: %s differs: %s has %s, %s has %s\n", f,
					primary, b.side(p.ref, f), s.name, b.side(s.ref, f))
				conflicts++
			}
		}
	}
	if conflicts > 0 {
		return exit.New(exit.Refused, "nothing changed; mend by hand (format.md \"Mending by hand\"), then lanex doctor")
	}
	// merge each remote that is ahead or apart, one commit each
	if err := b.resetTo(p.ref); err != nil {
		return err
	}
	merged := false
	for _, s := range states[1:] {
		if s.ahead == 0 {
			continue
		}
		env, err := b.commitEnv()
		if err != nil {
			return err
		}
		if _, err := b.gitEnv(ctx, env, "merge", "--quiet", "--no-ff", "--no-edit", "-m", "doctor -", s.ref); err != nil {
			b.resetTo(FetchedRef)
			return exit.New(exit.Failed, "the merge of %s failed; nothing changed (%v)", s.name, err)
		}
		fmt.Fprintf(os.Stderr, "lanex: merged %d commit(s) from %s\n", s.ahead, s.name)
		merged = true
	}
	if merged {
		pctx, cancel := context.WithTimeout(ctx, PushTimeout)
		_, err := b.git(pctx, "push", "--quiet", primary, "HEAD:refs/heads/main")
		cancel()
		if err != nil {
			b.resetTo(FetchedRef)
			return exit.New(exit.Failed, "the push to the primary %s failed; nothing changed, run lanex doctor again (%v)", primary, err)
		}
	}
	b.keep("HEAD")
	// every other remote up to the primary's main now
	head, _ := b.git(ctx, "rev-parse", "HEAD")
	for _, s := range states[1:] {
		if !s.reachable || s.commit == strings.TrimSpace(head) {
			continue
		}
		pctx, cancel := context.WithTimeout(ctx, gitx.FetchTimeout)
		_, err := b.git(pctx, "push", "--quiet", s.name, "HEAD:refs/heads/main")
		cancel()
		if err != nil {
			fmt.Fprintf(os.Stderr, "lanex: %s not updated: %v\n", s.name, err)
			findings++
		}
	}
	findings += b.hostChecks()
	if findings > 0 {
		return &exit.Error{Code: exit.Refused}
	}
	return nil
}

// doctorFetch fetches a remote's main to refs/lanex/doctor/<name>.
func (b *Board) doctorFetch(name string) *remoteState {
	s := &remoteState{name: name, ref: "refs/lanex/doctor/" + name}
	ctx, cancel := context.WithTimeout(context.Background(), gitx.FetchTimeout)
	defer cancel()
	b.git(ctx, "update-ref", "-d", s.ref)
	if _, err := b.git(ctx, "fetch", "--quiet", "--no-tags", name, "+refs/heads/main:"+s.ref); err != nil {
		empty, err := b.remoteEmpty(name)
		s.reachable, s.empty = err == nil, empty
		return s
	}
	s.reachable = true
	out, err := b.git(context.Background(), "log", "-1", "--format=%H %cI", s.ref)
	if f := strings.Fields(out); err == nil && len(f) == 2 {
		s.commit = f[0]
		if t, err := time.Parse(time.RFC3339, f[1]); err == nil {
			s.at = Stamp(t)
		}
	}
	return s
}

func (b *Board) isAncestor(a, c string) bool {
	_, err := b.git(context.Background(), "merge-base", "--is-ancestor", a, c)
	return err == nil
}

// count is how many commits to has that from lacks.
func (b *Board) count(from, to string) int {
	out, _ := b.git(context.Background(), "rev-list", "--count", from+".."+to)
	var n int
	fmt.Sscanf(strings.TrimSpace(out), "%d", &n)
	return n
}

// changed is the files that differ between two commits.
func (b *Board) changed(from, to string) map[string]bool {
	out, _ := b.git(context.Background(), "diff", "--name-only", "--no-renames", from, to)
	m := map[string]bool{}
	for _, f := range strings.Split(out, "\n") {
		if f = strings.TrimSpace(f); f != "" {
			m[f] = true
		}
	}
	return m
}

// side says what one side holds of a file: a claim's holder and since; otherwise the commit that last changed it.
func (b *Board) side(ref, file string) string {
	ctx := context.Background()
	data, err := b.git(ctx, "show", ref+":"+file)
	if strings.HasPrefix(file, "claims/") {
		if err != nil {
			return "no claim"
		}
		m := kv.Parse([]byte(data))
		return fmt.Sprintf("%s since %s", orDash(m["lane"]), orDash(m["since"]))
	}
	if err != nil {
		return "none"
	}
	c, _ := b.git(ctx, "log", "-1", "--format=%h", ref, "--", file)
	return strings.TrimSpace(c)
}

func orDash(s string) string {
	if s == "" {
		return "-"
	}
	return s
}

// hostChecks says what is wrong on this host: a repos path missing, writes left in pending. It returns how many.
func (b *Board) hostChecks() int {
	n := 0
	if f, err := os.Open(filepath.Join(b.Home, "repos")); err == nil {
		sc := bufio.NewScanner(f)
		for sc.Scan() {
			name, path, ok := strings.Cut(strings.TrimSpace(sc.Text()), " ")
			if !ok {
				continue
			}
			path = strings.TrimSpace(path)
			if _, err := os.Stat(path); err != nil {
				fmt.Fprintf(os.Stderr, "lanex: repo %s: %s is missing\n", name, path)
				n++
			}
		}
		f.Close()
	}
	if data, err := os.ReadFile(filepath.Join(b.Home, "pending")); err == nil {
		lines, oldest := 0, ""
		for _, line := range strings.Split(string(data), "\n") {
			if strings.TrimSpace(line) == "" {
				continue
			}
			lines++
			at, _, _ := strings.Cut(line, "\t")
			if oldest == "" || at < oldest {
				oldest = at
			}
		}
		if lines > 0 {
			fmt.Fprintf(os.Stderr, "lanex: %d pending write(s), the oldest from %s\n", lines, oldest)
			n++
		}
	}
	return n
}
