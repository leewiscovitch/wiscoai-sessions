package hook

import (
	"bufio"
	"fmt"
	"os"
	"path/filepath"
	"strings"

	"github.com/leewiscovitch/wiscoai-sessions/internal/board"
	"github.com/leewiscovitch/wiscoai-sessions/internal/kv"
)

func init() { board.FlushPending = Flush }

// pendingFile is $LANEX_HOME/pending: one write per line, fields separated by tabs: the time, the event, the
// lane, the host, the state the lane was in, then key=value for each of the event's fields (format.md).
func pendingFile(home string) string { return filepath.Join(home, "pending") }

// addPending appends a write a hook could not send (appending needs no lock).
func addPending(home string, ev Event, lane, host, state string) {
	fields := []string{ev.Time, ev.Name, lane, host, state}
	for _, kvp := range [][2]string{{"session", ev.Session}, {"cwd", ev.Cwd}, {"question", ev.Question},
		{"reason", ev.Reason}, {"boot", ev.Boot}, {"pid", ev.PID}} {
		if kvp[1] != "" {
			fields = append(fields, kvp[0]+"="+strings.ReplaceAll(kv.Clean(kvp[1]), "\t", " "))
		}
	}
	f, err := os.OpenFile(pendingFile(home), os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o644)
	if err != nil {
		return
	}
	defer f.Close()
	fmt.Fprintln(f, strings.Join(fields, "\t"))
}

type pending struct {
	ev                Event
	lane, host, state string
	line              string
}

func parsePending(line string) (pending, bool) {
	f := strings.Split(line, "\t")
	if len(f) < 5 {
		return pending{}, false
	}
	p := pending{ev: Event{Time: f[0], Name: f[1]}, lane: f[2], host: f[3], state: f[4], line: line}
	for _, x := range f[5:] {
		k, v, _ := strings.Cut(x, "=")
		switch k {
		case "session":
			p.ev.Session = v
		case "cwd":
			p.ev.Cwd = v
		case "question":
			p.ev.Question = v
		case "reason":
			p.ev.Reason = v
		case "boot":
			p.ev.Boot = v
		case "pid":
			p.ev.PID = v
		}
	}
	return p, Events[p.ev.Name] && board.NameRE.MatchString(p.lane)
}

// Flush sends the pending writes in their order, each as a write of its own: one whose lane is no longer in the
// state it was in (or on that host) is dropped. The first that cannot be sent stops the flush; it and the rest
// go back to pending. The file is moved aside first, so a hook's append meanwhile lands in a new one.
func Flush(b *board.Board) {
	file := pendingFile(b.Home)
	sending := file + ".sending"
	if _, err := os.Stat(sending); err != nil { // a flush that died leaves its lines there: sent first
		if os.Rename(file, sending) != nil {
			return
		}
	}
	f, err := os.Open(sending)
	if err != nil {
		return
	}
	var lines []string
	sc := bufio.NewScanner(f)
	for sc.Scan() {
		if l := strings.TrimSpace(sc.Text()); l != "" {
			lines = append(lines, sc.Text())
		}
	}
	f.Close()
	author := b.Author
	defer func() { b.Author = author }()
	for i, l := range lines {
		p, ok := parsePending(l)
		if !ok {
			continue // a line that cannot be read is dropped
		}
		if err := write(b, p.ev, p.lane, p.host, p.state); err != nil {
			putBack(file, lines[i:])
			break
		}
	}
	os.Remove(sending)
}

// putBack puts unsent lines in front of whatever arrived meanwhile.
func putBack(file string, lines []string) {
	newer, _ := os.ReadFile(file)
	text := strings.Join(lines, "\n") + "\n" + string(newer)
	tmp := file + ".new"
	if os.WriteFile(tmp, []byte(text), 0o644) == nil {
		os.Rename(tmp, file)
	}
}
