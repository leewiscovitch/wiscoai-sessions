package view

import (
	"encoding/json"
	"io"
	"sort"
	"strconv"

	"github.com/leewiscovitch/wiscoai-sessions/internal/board"
	"github.com/leewiscovitch/wiscoai-sessions/internal/queue"
)

// The --json document (commands.md): every key always there, unset values "", [], false or 0.
type jsonBoard struct {
	Format       int               `json:"format"`
	AsOf         string            `json:"as_of"`
	Stale        bool              `json:"stale"`
	Primary      string            `json:"primary"`
	Host         string            `json:"host"`
	Lanes        []jsonLane        `json:"lanes"`
	Things       []jsonThing       `json:"things"`
	Reservations []jsonReservation `json:"reservations"`
	Questions    []jsonQuestion    `json:"questions"`
	Beats        []jsonBeat        `json:"beats"`
	Limits       map[string]string `json:"limits"`
}

type jsonLane struct {
	Lane     string   `json:"lane"`
	State    string   `json:"state"`
	Reason   string   `json:"reason"`
	Since    string   `json:"since"`
	AgeS     int64    `json:"age_s"`
	Repo     string   `json:"repo"`
	Task     string   `json:"task"`
	Model    string   `json:"model"`
	Needs    string   `json:"needs"`
	Note     string   `json:"note"`
	Holds    []string `json:"holds"`
	Host     string   `json:"host"`
	Session  string   `json:"session"`
	Alive    string   `json:"alive"`
	Question string   `json:"question"`
	Asked    string   `json:"asked"`
	Plan     string   `json:"plan"`
	TaskID   string   `json:"task_id"`
	After    []string `json:"after"`
	Hold     bool     `json:"hold"`
	Priority int      `json:"priority"`
	Budget   string   `json:"budget"`
	Spent    string   `json:"spent"`
	Where    string   `json:"where"`
	Array    string   `json:"array"`
	Pushed   string   `json:"pushed"`
}

type jsonThing struct {
	Thing  string   `json:"thing"`
	Pools  []string `json:"pools"`
	Lane   string   `json:"lane"`
	For    string   `json:"for"`
	Since  string   `json:"since"`
	Host   string   `json:"host"`
	Lender string   `json:"lender"`
	Until  string   `json:"until"`
}

type jsonReservation struct {
	ID    string `json:"id"`
	Thing string `json:"thing"`
	For   string `json:"for"`
	From  string `json:"from"`
	Until string `json:"until"`
	Why   string `json:"why"`
}

type jsonQuestion struct {
	Lane     string `json:"lane"`
	Question string `json:"question"`
	Asked    string `json:"asked"`
}

type jsonBeat struct {
	Host  string   `json:"host"`
	Time  string   `json:"time"`
	Boot  string   `json:"boot"`
	Lanes []string `json:"lanes"`
	Fresh bool     `json:"fresh"`
}

func nz(xs []string) []string {
	if xs == nil {
		return []string{}
	}
	return xs
}

func stamp(t interface{ IsZero() bool }, s string) string {
	if t.IsZero() {
		return ""
	}
	return s
}

// JSON prints the board as one JSON object, the lanes in the board's order, the things in the order of things.
func JSON(w io.Writer, s *board.Snapshot) error {
	doc := jsonBoard{Format: board.Format, AsOf: board.Stamp(s.AsOf), Stale: s.Stale, Primary: s.Primary,
		Host: s.Host, Lanes: []jsonLane{}, Things: []jsonThing{}, Reservations: []jsonReservation{},
		Questions: []jsonQuestion{}, Beats: []jsonBeat{}, Limits: s.Limits}
	if doc.Limits == nil {
		doc.Limits = map[string]string{}
	}
	for _, r := range Rows(s) {
		rec := r.Rec
		if rec == nil {
			rec = map[string]string{}
		}
		prio, _ := strconv.Atoi(rec["priority"])
		l := jsonLane{Lane: r.Lane, State: r.State, Reason: r.Reason, Repo: rec["repo"], Task: rec["task"],
			Model: rec["model"], Needs: rec["needs"], Note: rec["note"], Holds: nz(r.Holds), Host: rec["host"],
			Session: rec["session"], Alive: s.Alive(r.Lane), Question: rec["question"], Asked: rec["asked"], Plan: rec["plan"],
			TaskID: rec["task_id"], After: nz(queue.List(rec["after"], ",")), Hold: rec["hold"] == "1",
			Priority: prio, Budget: rec["budget"], Spent: rec["spent"], Where: rec["where"], Array: rec["array"],
			Pushed: rec["pushed"]}
		if !r.Since.IsZero() {
			l.Since = board.Stamp(r.Since)
			l.AgeS = max(0, int64(s.Now.Sub(r.Since).Seconds()))
		}
		if r.Rec == nil {
			l.Task = r.What
		}
		doc.Lanes = append(doc.Lanes, l)
	}
	for _, t := range s.Things {
		c := s.Claims[t.Name]
		doc.Things = append(doc.Things, jsonThing{Thing: t.Name, Pools: nz(t.Pools), Lane: c["lane"], For: c["for"],
			Since: c["since"], Host: c["host"], Lender: c["lender"], Until: c["until"]})
	}
	for _, r := range s.Reservations {
		doc.Reservations = append(doc.Reservations, jsonReservation{ID: r.ID, Thing: r.Thing, For: r.For,
			From: stamp(r.From, board.Stamp(r.From)), Until: stamp(r.Until, board.Stamp(r.Until)), Why: r.Why})
	}
	var hosts []string
	for h := range s.Beats {
		hosts = append(hosts, h)
	}
	sort.Strings(hosts)
	for _, h := range hosts {
		bt := s.Beats[h]
		doc.Beats = append(doc.Beats, jsonBeat{Host: h, Time: stamp(bt.Time, board.Stamp(bt.Time)), Boot: bt.Boot,
			Lanes: nz(bt.Lanes), Fresh: bt.Fresh(s.Now)})
	}
	for _, q := range Questions(s) {
		doc.Questions = append(doc.Questions, jsonQuestion{Lane: q.Lane, Question: q.Question,
			Asked: stamp(q.Asked, board.Stamp(q.Asked))})
	}
	enc := json.NewEncoder(w)
	enc.SetEscapeHTML(false)
	return enc.Encode(doc)
}
