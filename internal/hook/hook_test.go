package hook

import "testing"

func TestIsSessionProgram(t *testing.T) {
	cases := []struct {
		argv []string
		want bool
	}{
		{[]string{"/home/u/.local/share/claude/versions/2.1.337", "--print", "--session-id", "x"}, true},
		{[]string{"claude"}, true},
		{[]string{"/usr/local/bin/claude", "--resume"}, true},
		{[]string{"claude", "remote-control", "--name", "h"}, false},
		{[]string{"node", "/usr/lib/node_modules/@anthropic-ai/claude-code/cli.js"}, true},
		{[]string{"/bin/sh", "-c", "lanex hook start"}, false},
		{[]string{"bash", "-c", "while true; do claude remote-control; done"}, false},
		{nil, false},
	}
	for _, c := range cases {
		if got := isSessionProgram(c.argv); got != c.want {
			t.Errorf("isSessionProgram(%q) = %v, want %v", c.argv, got, c.want)
		}
	}
}

func TestApplyLeavesAnotherSessionAlone(t *testing.T) {
	rec := map[string]string{"state": "running", "session": "abc", "host": "h"}
	if Apply(rec, Event{Name: "turn-end", Session: "xyz", Time: "t"}, "h", false) {
		t.Fatal("another session's turn-end changed the lane")
	}
	if !Apply(rec, Event{Name: "start", Session: "xyz", Time: "t"}, "h", false) || rec["session"] != "xyz" {
		t.Fatal("start did not take the lane over")
	}
}
