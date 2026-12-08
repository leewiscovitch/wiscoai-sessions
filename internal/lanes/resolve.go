package lanes

import (
	"bufio"
	"errors"
	"fmt"
	"io/fs"
	"os"
	"path/filepath"
	"sort"
	"strings"

	"github.com/leewiscovitch/wiscoai-sessions/internal/board"
	"github.com/leewiscovitch/wiscoai-sessions/internal/exit"
)

// ResolveGiven is the lane a command means without a board: the one given, else $LANEX_LANE; none, exit 2.
func ResolveGiven(given string) (string, error) {
	lane := given
	if lane == "" {
		lane = os.Getenv("LANEX_LANE")
	}
	if lane == "" {
		return "", exit.New(exit.Usage, "which lane? --lane <name>")
	}
	if !board.NameRE.MatchString(lane) {
		return "", exit.New(exit.Usage, "bad lane name '%s'", lane)
	}
	return lane, nil
}

// Resolve is the lane a command means: the one given, else $LANEX_LANE, else the lane whose worktree on this host
// holds the current folder (read from the local copy of the board), else exit 2 "which lane?". It never guesses.
func Resolve(b *board.Board, given string) (string, error) {
	if given != "" || os.Getenv("LANEX_LANE") != "" {
		return ResolveGiven(given)
	}
	if lane := laneFromFolder(b); lane != "" {
		return lane, nil
	}
	return ResolveGiven("")
}

// laneFromFolder: the lane whose worktree (its repo's path on this host, "-<lane>") holds the current folder.
func laneFromFolder(b *board.Board) string {
	here, err := os.Getwd()
	if err != nil {
		return ""
	}
	here, _ = filepath.EvalSymlinks(here)
	repos, _ := Repos(b.Home)
	for _, lane := range LaneNames(b.Dir) {
		rec, ok, _ := Load(b.Dir, lane)
		if !ok {
			continue
		}
		path, ok := repos[rec["repo"]]
		if !ok {
			continue
		}
		wt, err := filepath.EvalSymlinks(path + "-" + lane)
		if err != nil {
			continue
		}
		if here == wt || strings.HasPrefix(here, wt+"/") {
			return lane
		}
	}
	return ""
}

// LaneNames lists lanes/ in the tree, sorted.
func LaneNames(tree string) []string {
	entries, _ := os.ReadDir(filepath.Join(tree, "lanes"))
	var names []string
	for _, e := range entries {
		if board.NameRE.MatchString(e.Name()) {
			names = append(names, e.Name())
		}
	}
	sort.Strings(names)
	return names
}

// Repos reads $LANEX_HOME/repos: "<name> <path>" per line, the main checkout of each repo this host has.
func Repos(home string) (map[string]string, error) {
	f, err := os.Open(filepath.Join(home, "repos"))
	if errors.Is(err, fs.ErrNotExist) {
		return map[string]string{}, nil
	}
	if err != nil {
		return nil, exit.New(exit.Failed, "cannot read %s/repos: %v", home, err)
	}
	defer f.Close()
	m := map[string]string{}
	sc := bufio.NewScanner(f)
	for sc.Scan() {
		name, path, ok := strings.Cut(strings.TrimSpace(sc.Text()), " ")
		if ok && name != "" {
			if _, seen := m[name]; !seen {
				m[name] = strings.TrimSpace(path)
			}
		}
	}
	return m, sc.Err()
}

// Repo is the path of a repo on this host, by its name; not in repos: exit 3, naming the file.
func Repo(name string) (string, error) {
	home := board.HomeDir()
	repos, err := Repos(home)
	if err != nil {
		return "", err
	}
	p, ok := repos[name]
	if !ok {
		return "", exit.New(exit.Failed, "the repo %s is not in %s/repos on this host", name, home)
	}
	return p, nil
}

// addRepo adds "<name> <path>" to repos; a name there with another path is refused.
func addRepo(home, name, path string) error {
	repos, err := Repos(home)
	if err != nil {
		return err
	}
	if p, ok := repos[name]; ok {
		if p == path {
			return nil
		}
		return exit.New(exit.Refused, "the repo name %s is %s on this host, not %s (%s/repos)", name, p, path, home)
	}
	f, err := os.OpenFile(filepath.Join(home, "repos"), os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o644)
	if err != nil {
		return exit.New(exit.Failed, "cannot write %s/repos: %v", home, err)
	}
	defer f.Close()
	_, err = fmt.Fprintf(f, "%s %s\n", name, path)
	return err
}
