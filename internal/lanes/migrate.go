package lanes

import (
	"errors"
	"fmt"
	"io"
	"io/fs"
	"os"
	"path/filepath"
	"sort"
	"strings"

	"github.com/leewiscovitch/wiscoai-sessions/internal/board"
	"github.com/leewiscovitch/wiscoai-sessions/internal/exit"
	"github.com/leewiscovitch/wiscoai-sessions/internal/kv"
)

// oldStore is what the bash script kept in its folder: `things`, `claims/<thing>`, `lanes/<lane>`.
type oldStore struct {
	things string                       // the file as it is
	claims map[string]map[string]string // by thing
	lanes  map[string]map[string]string // by lane
}

// readOld reads the script's files from a folder. No `things` there: exit 3 (the script's own message).
func readOld(dir string) (*oldStore, error) {
	data, err := os.ReadFile(filepath.Join(dir, "things"))
	if err != nil {
		return nil, exit.New(exit.Failed, "%s/things cannot be read", dir)
	}
	s := &oldStore{things: string(data), claims: map[string]map[string]string{}, lanes: map[string]map[string]string{}}
	for _, part := range []struct {
		sub string
		to  map[string]map[string]string
	}{{"claims", s.claims}, {"lanes", s.lanes}} {
		entries, err := os.ReadDir(filepath.Join(dir, part.sub))
		if errors.Is(err, fs.ErrNotExist) {
			continue
		}
		if err != nil {
			return nil, exit.New(exit.Failed, "cannot read %s/%s: %v", dir, part.sub, err)
		}
		for _, e := range entries {
			// the script's half-written files (.new.XXXXXX) and anything that is not a name are skipped
			if e.IsDir() || !board.NameRE.MatchString(e.Name()) {
				continue
			}
			m, err := kv.Load(filepath.Join(dir, part.sub, e.Name()))
			if err != nil {
				return nil, exit.New(exit.Failed, "cannot read %s/%s/%s: %v", dir, part.sub, e.Name(), err)
			}
			part.to[e.Name()] = m
		}
	}
	return s, nil
}

// MigrateCmd is `lanex migrate [--from <folder>]` (commands.md): the script's files read once into the board, in
// one commit `migrate -`; refused on a board that has a thing, a claim or a lane. The old files are left as they
// are, so the script still reads them until the switch (Task 9 of the plan).
func MigrateCmd(args []string, stdout io.Writer) error {
	const usage = "usage: lanex migrate [--from <folder>]"
	home := board.HomeDir()
	from := home
	for i := 0; i < len(args); i++ {
		switch args[i] {
		case "--from":
			if i+1 >= len(args) {
				return exit.New(exit.Usage, usage)
			}
			from = args[i+1]
			i++
		default:
			return exit.New(exit.Usage, "unknown option %s", args[i])
		}
	}
	old, err := readOld(from)
	if err != nil {
		return err
	}
	// Each lane's repo: the path's last part is the name; the worktree must be <repo>-<lane>, as the script
	// itself demanded before touching one (a hand-edited file could name another lane's folder)
	repos, err := Repos(home)
	if err != nil {
		return err
	}
	names := map[string]string{} // repo name -> path
	laneNames := make([]string, 0, len(old.lanes))
	for lane := range old.lanes {
		laneNames = append(laneNames, lane)
	}
	sort.Strings(laneNames)
	for _, lane := range laneNames {
		rec := old.lanes[lane]
		path := strings.TrimRight(rec["repo"], "/")
		if path == "" {
			return exit.New(exit.Refused, "lane %s has no repo=; mend %s/lanes/%s by hand", lane, from, lane)
		}
		if wt := rec["worktree"]; wt != "" && wt != path+"-"+lane {
			return exit.New(exit.Refused, "lane %s: its worktree= is '%s', not %s-%s; mend %s/lanes/%s by hand",
				lane, wt, path, lane, from, lane)
		}
		name := filepath.Base(path)
		if !board.NameRE.MatchString(name) {
			return exit.New(exit.Refused, "lane %s: bad repo name '%s' (the path's last part)", lane, name)
		}
		if p, ok := names[name]; ok && p != path {
			return exit.New(exit.Refused, "two repos named %s: %s and %s", name, p, path)
		}
		if p, ok := repos[name]; ok && p != path {
			return exit.New(exit.Refused, "repo name %s is %s here", name, p)
		}
		names[name] = path
	}
	b, err := board.Open(home)
	if err != nil {
		return err
	}
	defer b.Close()
	host := b.Host
	things := 0
	for _, line := range strings.Split(old.things, "\n") {
		if strings.TrimSpace(line) != "" {
			things++
		}
	}
	err = b.Write("migrate -", func(tree string) error {
		ts, err := board.ReadThings(tree)
		if err != nil {
			return err
		}
		if len(ts) > 0 || len(LaneNames(tree)) > 0 || hasEntries(filepath.Join(tree, "claims")) {
			return fmt.Errorf("the board is not empty; nothing migrated: %w", board.ErrRefused)
		}
		if err := os.WriteFile(filepath.Join(tree, "format"), []byte(fmt.Sprintf("%d\n", board.Format)), 0o644); err != nil {
			return exit.New(exit.Failed, "cannot write format: %v", err)
		}
		var lines []string
		for _, line := range strings.Split(old.things, "\n") {
			if f := strings.Fields(line); len(f) > 0 {
				lines = append(lines, strings.Join(f, " "))
			}
		}
		text := strings.Join(lines, "\n")
		if text != "" {
			text += "\n"
		}
		if err := os.WriteFile(filepath.Join(tree, "things"), []byte(text), 0o644); err != nil {
			return exit.New(exit.Failed, "cannot write things: %v", err)
		}
		for thing, c := range old.claims {
			c = copyRec(c)
			c["host"] = host
			if err := kv.Save(filepath.Join(tree, "claims", thing), ClaimKeys, c); err != nil {
				return exit.New(exit.Failed, "cannot write claims/%s: %v", thing, err)
			}
		}
		for lane, rec := range old.lanes {
			rec = copyRec(rec)
			rec["repo"] = filepath.Base(strings.TrimRight(rec["repo"], "/"))
			delete(rec, "worktree")
			delete(rec, "branch")
			if rec["state"] == "open" || rec["state"] == "" {
				rec["state"] = "queued"
			}
			rec["host"] = host
			if err := Save(tree, lane, rec); err != nil {
				return err
			}
		}
		return nil
	})
	if err != nil {
		return err
	}
	repoNames := make([]string, 0, len(names))
	for n := range names {
		repoNames = append(repoNames, n)
	}
	sort.Strings(repoNames)
	for _, n := range repoNames {
		if err := addRepo(home, n, names[n]); err != nil {
			return err
		}
	}
	fmt.Fprintf(os.Stderr, "lanex: migrated %d thing(s), %d claim(s), %d lane(s)\n", things, len(old.claims), len(old.lanes))
	return nil
}

func copyRec(m map[string]string) map[string]string {
	c := make(map[string]string, len(m))
	for k, v := range m {
		c[k] = v
	}
	return c
}

// hasEntries: the folder exists and holds a file.
func hasEntries(dir string) bool {
	entries, _ := os.ReadDir(dir)
	return len(entries) > 0
}
