package view

import (
	"fmt"
	"io"
	"sort"
	"strconv"
	"strings"
	"time"

	"github.com/leewiscovitch/wiscoai-sessions/internal/board"
	"github.com/leewiscovitch/wiscoai-sessions/internal/queue"
)

// Row is a line of the board: a lane, or a name that holds claims with no lane record (the owner's).
type Row struct {
	Lane, State, Model, What, Reason string
	Since                            time.Time
	Holds                            []string
	Rec                              map[string]string // nil for a claims-only row
}

// order is the states' order on the board; a state not listed comes after done.
var order = map[string]int{"running": 0, "waiting": 1, "idle": 2, "paused": 3, "stopped": 4, "lost": 5, "queued": 6,
	"done": 7}

func rank(st string) int {
	if r, ok := order[st]; ok {
		return r
	}
	return len(order)
}

func parse(t string) time.Time {
	v, _ := time.Parse(time.RFC3339, t)
	return v
}

// Rows are the board's lines in its order: running, waiting, idle, paused, stopped, lost, queued (the highest
// priority first, then the oldest: the start order until next is built), done; the oldest first inside a state;
// then one row for each name holding a claim with no record, by name.
func Rows(s *board.Snapshot) []Row {
	var rows []Row
	for _, name := range s.LaneNames() {
		rec := s.Lanes[name]
		r := Row{Lane: name, State: rec["state"], Model: rec["model"], Since: parse(rec["since"]),
			Holds: s.Holds(name), Rec: rec, Reason: queue.Reason(s, name)}
		r.What = what(r)
		switch s.Alive(name) {
		case "silent":
			r.What = Silent(s, rec["host"])
		case "lost":
			if r.State != "lost" {
				r.State, r.What = "lost", "not in "+rec["host"]+"'s beat"
			}
		}
		rows = append(rows, r)
	}
	sort.SliceStable(rows, func(i, j int) bool {
		a, b := rows[i], rows[j]
		if rank(a.State) != rank(b.State) {
			return rank(a.State) < rank(b.State)
		}
		if a.State == "queued" {
			pa, _ := strconv.Atoi(a.Rec["priority"])
			pb, _ := strconv.Atoi(b.Rec["priority"])
			if pa != pb {
				return pa > pb
			}
		}
		return a.Since.Before(b.Since)
	})
	holders := map[string]*Row{}
	var names []string
	for _, t := range s.Things {
		c, ok := s.Claims[t.Name]
		if !ok {
			continue
		}
		l := c["lane"]
		if _, lane := s.Lanes[l]; lane {
			continue
		}
		r, ok := holders[l]
		if !ok {
			r = &Row{Lane: l, State: "held", What: c["for"], Since: parse(c["since"])}
			holders[l] = r
			names = append(names, l)
		}
		r.Holds = append(r.Holds, t.Name)
		if since := parse(c["since"]); since.Before(r.Since) {
			r.Since = since
		}
	}
	sort.Strings(names)
	for _, n := range names {
		rows = append(rows, *holders[n])
	}
	return rows
}

// Silent is a silent host's WHAT: "<host> silent since <HH:MM>" (its last beat), or "<host> silent (no beat)".
func Silent(s *board.Snapshot, host string) string {
	if bt, ok := s.Beats[host]; ok {
		return host + " silent since " + queue.Clock(bt.Time)
	}
	return host + " silent (no beat)"
}

// what is the WHAT column: waiting "? <question>"; queued "(<reason>) <task>"; lost and paused the note; else the
// note, or the task when there is none.
func what(r Row) string {
	rec := r.Rec
	switch r.State {
	case "waiting":
		q := rec["question"]
		if q == "" {
			q = rec["note"]
		}
		return "? " + q
	case "queued":
		return strings.TrimSpace("(" + r.Reason + ") " + rec["task"])
	case "lost", "paused":
		return rec["note"]
	}
	if rec["note"] != "" {
		return rec["note"]
	}
	return rec["task"]
}

// Age is a duration as the board shows it, rounded down: 45s, 12m, 2h, 1d; a time ahead of the clock is 0s.
func Age(since, now time.Time) string {
	d := now.Sub(since)
	switch {
	case since.IsZero():
		return "-"
	case d < time.Minute:
		return fmt.Sprintf("%ds", max(0, int(d.Seconds())))
	case d < time.Hour:
		return fmt.Sprintf("%dm", int(d.Minutes()))
	case d < 24*time.Hour:
		return fmt.Sprintf("%dh", int(d.Hours()))
	}
	return fmt.Sprintf("%dd", int(d.Hours()/24))
}

func dash(s string) string {
	if s == "" {
		return "-"
	}
	return s
}

// Board prints the board: the stale line when the primary did not answer, the lanes' table fitted to width (cut
// with "…", one line per lane; nothing cut with wide), then the questions and the free and reserved things.
func Board(w io.Writer, s *board.Snapshot, width int, wide bool) {
	line := func(text string) {
		if !wide {
			text = Cut(text, width)
		}
		fmt.Fprintln(w, text)
	}
	if s.Stale {
		line(board.StaleLine(s.AsOf))
	}
	head := []string{"LANE", "STATE", "AGE", "MODEL", "HOLDS", "WHAT"}
	table := [][]string{head}
	for _, r := range Rows(s) {
		table = append(table, []string{r.Lane, dash(r.State), Age(r.Since, s.Now), dash(r.Model),
			dash(strings.Join(r.Holds, ",")), dash(r.What)})
	}
	// cut first: HOLDS, MODEL, STATE, then LANE (the name is what the owner looks for); AGE is short already
	cols := []Col{{Cap: 16, Min: 5, Cut: 1}, {Min: 4, Cut: 2}, {Min: 3}, {Min: 3, Cut: 3}, {Cap: 24, Min: 3, Cut: 4}, {}}
	for _, row := range table {
		for i, v := range row {
			cols[i].Natural = max(cols[i].Natural, Width(v))
		}
	}
	var widths []int
	if wide {
		for _, c := range cols {
			widths = append(widths, c.Natural)
		}
	} else {
		widths = Fit(cols, width)
	}
	for _, row := range table {
		var b strings.Builder
		for i, v := range row {
			if i == len(row)-1 {
				if !wide {
					v = Cut(v, widths[i])
				}
				b.WriteString(v)
				break
			}
			if !wide {
				v = Cut(v, widths[i])
			}
			b.WriteString(Pad(v, widths[i]))
			b.WriteString(strings.Repeat(" ", Gap))
		}
		fmt.Fprintln(w, strings.TrimRight(b.String(), " "))
	}
	fmt.Fprintln(w)
	if qs := Questions(s); len(qs) > 0 {
		var parts []string
		for _, q := range qs {
			parts = append(parts, fmt.Sprintf("%s (%s): %s", q.Lane, Age(q.Asked, s.Now), q.Question))
		}
		line("questions: " + strings.Join(parts, "; "))
	}
	var free []string
	for _, t := range s.Things {
		if _, held := s.Claims[t.Name]; !held {
			free = append(free, t.Name)
		}
	}
	text := "free: " + dash(strings.Join(free, ", "))
	var kept []string
	for _, r := range s.Reservations {
		if !r.Ended(s.Now) {
			kept = append(kept, fmt.Sprintf("%s for %s from %s", r.Thing, r.For, queue.Clock(r.From)))
		}
	}
	if len(kept) > 0 {
		text += "     reserved: " + strings.Join(kept, "; ")
	}
	line(text)
}

// Question is an open question on the board.
type Question struct {
	Lane, Question string
	Asked          time.Time
}

// Questions are the open questions, the oldest first.
func Questions(s *board.Snapshot) []Question {
	var qs []Question
	for _, name := range s.LaneNames() {
		rec := s.Lanes[name]
		if rec["state"] == "waiting" && rec["question"] != "" {
			qs = append(qs, Question{Lane: name, Question: rec["question"], Asked: parse(rec["asked"])})
		}
	}
	sort.SliceStable(qs, func(i, j int) bool { return qs[i].Asked.Before(qs[j].Asked) })
	return qs
}
