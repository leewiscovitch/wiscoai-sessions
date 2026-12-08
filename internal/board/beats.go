package board

import (
	"context"
	"strings"
	"time"

	"github.com/leewiscovitch/wiscoai-sessions/internal/kv"
)

// BeatRef is a host's beat on the board's remotes: refs/beats/<host>, a blob, pushed by force (format.md).
func BeatRef(host string) string { return "refs/beats/" + host }

// FreshFor is how long a beat stays fresh: three beats of two minutes.
const FreshFor = 6 * time.Minute

// Beat is a host's last beat as read.
type Beat struct {
	Host  string
	Time  time.Time
	Boot  string
	Lanes []string
}

// Fresh: less than FreshFor behind the clock, or ahead of it (clocks differ between hosts).
func (bt Beat) Fresh(now time.Time) bool { return !bt.Time.IsZero() && now.Sub(bt.Time) < FreshFor }

// Names: the beat names the lane as alive.
func (bt Beat) Names(lane string) bool {
	for _, l := range bt.Lanes {
		if l == lane {
			return true
		}
	}
	return false
}

// fetchBeats brings every host's beat from the remote (no history: the refs are forced).
func (b *Board) fetchBeats(remote string) {
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	b.git(ctx, "fetch", "--quiet", "--no-tags", remote, "+refs/beats/*:refs/beats/*")
}

// Beats reads the beats in the clone, by host.
func (b *Board) Beats() map[string]Beat {
	out := map[string]Beat{}
	refs, err := b.git(context.Background(), "for-each-ref", "--format=%(refname)", "refs/beats/")
	if err != nil {
		return out
	}
	for _, ref := range strings.Fields(refs) {
		host := strings.TrimPrefix(ref, "refs/beats/")
		text, err := b.git(context.Background(), "cat-file", "blob", ref)
		if err != nil {
			continue
		}
		m := kv.Parse([]byte(text))
		bt := Beat{Host: host, Boot: m["boot"], Lanes: strings.Fields(m["lanes"])}
		bt.Time, _ = time.Parse(time.RFC3339, m["time"])
		out[host] = bt
	}
	return out
}

// PushBeat pushes this host's beat to the primary by force: a blob, no commit, no history.
func (b *Board) PushBeat(bt Beat) error {
	text := kv.Format([]string{"time", "boot", "lanes"}, map[string]string{"time": Stamp(bt.Time), "boot": bt.Boot,
		"lanes": strings.Join(bt.Lanes, " ")})
	blob, err := b.gitStdin(string(text), "hash-object", "-w", "--stdin")
	if err != nil {
		return err
	}
	ctx, cancel := context.WithTimeout(context.Background(), PushTimeout)
	defer cancel()
	_, err = b.git(ctx, "push", "--quiet", "--force", b.Primary(), strings.TrimSpace(blob)+":"+BeatRef(bt.Host))
	return err
}
