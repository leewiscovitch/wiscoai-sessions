package lanes

import (
	"strings"

	"github.com/leewiscovitch/wiscoai-sessions/internal/board"
	"github.com/leewiscovitch/wiscoai-sessions/internal/exit"
	"github.com/leewiscovitch/wiscoai-sessions/internal/kv"
)

// flags reads "--name value" options (each must be in want, value cleaned of newlines) and the bare arguments,
// in order. A flag without a value is exit 2 with want's message for it.
func flags(args []string, want map[string]string, bools ...string) (map[string]string, []string, error) {
	opts := map[string]string{}
	var rest []string
	for i := 0; i < len(args); i++ {
		a := args[i]
		if msg, ok := want[a]; ok {
			if i+1 >= len(args) {
				return nil, nil, exit.New(exit.Usage, "%s", msg)
			}
			i++
			opts[a] = kv.Clean(args[i])
			continue
		}
		isBool := false
		for _, b := range bools {
			if a == b {
				opts[a] = "1"
				isBool = true
			}
		}
		if isBool {
			continue
		}
		if strings.HasPrefix(a, "-") && a != "-" {
			return nil, nil, exit.New(exit.Usage, "unknown option %s", a)
		}
		rest = append(rest, a)
	}
	return opts, rest, nil
}

// laneArg is [<lane>] or --lane <lane>, resolved (the script's lane_arg).
func laneArg(b *board.Board, args []string, bools ...string) (string, map[string]string, error) {
	opts, rest, err := flags(args, map[string]string{"--lane": "--lane needs a name"}, bools...)
	if err != nil {
		return "", nil, err
	}
	given := opts["--lane"]
	for _, r := range rest {
		if given != "" {
			return "", nil, exit.New(exit.Usage, "one lane at a time")
		}
		given = r
	}
	lane, err := Resolve(b, given)
	return lane, opts, err
}

// mustLane reads a lane's record; none is exit 2 "unknown lane".
func mustLane(tree, lane string) (map[string]string, error) {
	rec, ok, err := Load(tree, lane)
	if err != nil {
		return nil, err
	}
	if !ok {
		return nil, exit.New(exit.Usage, "unknown lane '%s'", lane)
	}
	return rec, nil
}

// openBoard opens the host's board for a command run by the lane (resolved later), the clock read once.
func openBoard() (*board.Board, error) {
	if _, err := board.Now(); err != nil {
		return nil, err
	}
	return board.Open(board.HomeDir())
}

func now() string {
	t, _ := board.Now()
	return board.Stamp(t)
}
