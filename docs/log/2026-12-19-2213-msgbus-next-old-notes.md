# 2026-12-19 · lane msgbus-next · stop-yes T1: a note is shown whole to one session of a lane

Model: opus. Started by the coordinator; the owner's yes to it (2026-12-19 about 22:06 UTC): "Approve as is"; the
fix itself he approved in the plan's session ("approved").

## Done

- `bin/lanex-msg`: what carries to a lane's next session (`CARRIES`: an answer, a question, a task, a stop) is the
  flow plan's 24 hours as before; a `note` or `nudge` is shown whole to one session of a lane. The next session gets
  one line once, at its start, a prompt, a turn's end or `read`: `<n> notes of the last 24 hours were shown to
  another session of this lane and are not repeated: lanex msg read --notes` (counted and marked `seen_by count` in
  the showing's own transaction). Not at a tool call or a question box's end. `read --notes` gives them in full, as
  often as asked
- Six tests (`TestNotes`); six earlier second-session tests moved from a note to an answer. 143 pass; `./test`
- The contract (`docs/lanex/msg.md` "Words", `read`, the hooks' table), `AGENTS.md`, the plan's status note; the
  flow plan's open task closed in its "Status notes"

## Next

T2 (`send --urgency stop`, the lane's stop file) in this lane, model opus. Hosts get T1 through their clone; a
running watcher needs no restart.

Next block: stop-yes T2 in lane msgbus-next, model opus.
