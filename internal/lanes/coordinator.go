package lanes

import (
	"fmt"
	"io"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strings"

	"github.com/leewiscovitch/wiscoai-sessions/internal/board"
	"github.com/leewiscovitch/wiscoai-sessions/internal/exit"
	"github.com/leewiscovitch/wiscoai-sessions/internal/kv"
)

// CoordinatorKeys is the order of the keys of `coordinator` and of its history files (format.md).
var CoordinatorKeys = []string{"session", "since", "host", "note"}

var sessionRE = regexp.MustCompile(`^[A-Za-z0-9][A-Za-z0-9_.:-]*$`)

const coordinatorUsage = `usage: lanex coordinator set <session-id> [--note "<text>"] | lanex coordinator [--history|--line]`

// CoordinatorCmd is `lanex coordinator` (commands.md): `set` writes the current coordinator onto the board and
// keeps the one before it in coordinators/; bare it prints the current one (exit 1 when none); --history the list,
// newest first; --line the SessionStart hook's one line, nothing when none (exit 0). Why: a session or job that
// started or reloaded by itself learns whom to report to by reading the board, from any host.
func CoordinatorCmd(args []string, stdout io.Writer) error {
	if len(args) > 0 && args[0] == "set" {
		return coordinatorSet(args[1:])
	}
	mode := ""
	for _, a := range args {
		if (a != "--history" && a != "--line") || mode != "" {
			return exit.New(exit.Usage, coordinatorUsage)
		}
		mode = a
	}
	b, err := board.Open(board.HomeDir())
	if err != nil {
		return err
	}
	defer b.Close()
	stale, asOf, err := b.Read()
	if err != nil {
		return err
	}
	cur, ok, err := kv.LoadOrEmpty(filepath.Join(b.Dir, "coordinator"))
	if err != nil {
		return exit.New(exit.Failed, "cannot read coordinator: %v", err)
	}
	if mode == "--line" {
		if ok {
			fmt.Fprintf(stdout, "coordinator: %s (since %s)\n", cur["session"], cur["since"])
		}
		return nil
	}
	if stale {
		fmt.Fprintln(stdout, board.StaleLine(asOf))
	}
	if !ok {
		return &exit.Error{Code: exit.Refused, Msg: "no coordinator set"}
	}
	if mode == "" {
		_, err = stdout.Write(kv.Format(CoordinatorKeys, cur))
		return err
	}
	rows := []map[string]string{cur}
	names, _ := filepath.Glob(filepath.Join(b.Dir, "coordinators", "*"))
	sort.Sort(sort.Reverse(sort.StringSlice(names)))
	for _, n := range names {
		m, err := kv.Load(n)
		if err != nil {
			return exit.New(exit.Failed, "cannot read %s: %v", n, err)
		}
		rows = append(rows, m)
	}
	for _, m := range rows {
		fmt.Fprintf(stdout, "%s %s %s %s\n", m["since"], m["session"], m["host"], m["note"])
	}
	return nil
}

func coordinatorSet(args []string) error {
	id, note := "", ""
	for i := 0; i < len(args); i++ {
		switch {
		case args[i] == "--note" && i+1 < len(args):
			note = kv.Clean(args[i+1])
			i++
		case strings.HasPrefix(args[i], "-") || id != "":
			return exit.New(exit.Usage, coordinatorUsage)
		default:
			id = args[i]
		}
	}
	if id == "" {
		return exit.New(exit.Usage, coordinatorUsage)
	}
	if !sessionRE.MatchString(id) {
		return exit.New(exit.Usage, "bad session id '%s'", id)
	}
	b, err := openBoard()
	if err != nil {
		return err
	}
	defer b.Close()
	b.Author = callerOrDash(b)
	return b.Write("coordinator - "+id, func(tree string) error {
		cur := filepath.Join(tree, "coordinator")
		if old, ok, err := kv.LoadOrEmpty(cur); err != nil {
			return exit.New(exit.Failed, "cannot read coordinator: %v", err)
		} else if ok {
			stamp := strings.ReplaceAll(old["since"], ":", "")
			if stamp == "" {
				stamp = "unknown"
			}
			if err := os.MkdirAll(filepath.Join(tree, "coordinators"), 0o755); err != nil {
				return exit.New(exit.Failed, "cannot make coordinators/: %v", err)
			}
			n := 1
			for {
				dst := filepath.Join(tree, "coordinators", fmt.Sprintf("%s-%d", stamp, n))
				if _, err := os.Lstat(dst); err != nil {
					if err := os.Rename(cur, dst); err != nil {
						return exit.New(exit.Failed, "cannot keep the earlier coordinator: %v", err)
					}
					break
				}
				n++
			}
		}
		rec := map[string]string{"session": id, "since": now(), "host": board.Host(), "note": note}
		if err := kv.Save(cur, CoordinatorKeys, rec); err != nil {
			return exit.New(exit.Failed, "cannot write coordinator: %v", err)
		}
		return nil
	})
}
