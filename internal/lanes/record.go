package lanes

import (
	"path/filepath"

	"github.com/leewiscovitch/wiscoai-sessions/internal/exit"
	"github.com/leewiscovitch/wiscoai-sessions/internal/kv"
)

// LaneKeys is the order of a lane record's keys (format.md, "lanes/<lane>").
var LaneKeys = []string{"repo", "task", "model", "needs", "state", "note", "since", "plan", "task_id", "after",
	"hold", "priority", "budget", "spent", "array", "where", "session", "host", "boot", "pid", "started", "pushed",
	"question", "asked", "quiet_until"}

// States are the eight a lane can be in; "open", the script's name, is stored as queued.
var States = []string{"queued", "running", "waiting", "idle", "paused", "stopped", "lost", "done"}

// Load reads lanes/<lane> from the tree as a map (unknown keys kept); ok false when there is no such lane.
func Load(tree, lane string) (map[string]string, bool, error) {
	m, ok, err := kv.LoadOrEmpty(filepath.Join(tree, "lanes", lane))
	if err != nil {
		return nil, false, exit.New(exit.Failed, "cannot read lanes/%s: %v", lane, err)
	}
	return m, ok, nil
}

// Save writes lanes/<lane> in the tree.
func Save(tree, lane string, m map[string]string) error {
	if err := kv.Save(filepath.Join(tree, "lanes", lane), LaneKeys, m); err != nil {
		return exit.New(exit.Failed, "cannot write lanes/%s: %v", lane, err)
	}
	return nil
}
