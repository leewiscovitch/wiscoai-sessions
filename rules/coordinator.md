# The coordinator

For the one session the owner drives lanes through. Not imported: read at start.

## What it is

- **One coordinator** on the main host drives the lanes of every repo (`lanes.md`): opens them, starts their
  sessions, reports, tidies. The owner pastes no `lanex` command.
- **The board.** "Update?" and "what needs me?": read `lanex` and the sessions it started (`list_sessions`, its
  children), not transcripts. Waiting lanes and their questions first.
- **Starting a lane:** `lanex open <lane> --repo <path>`, then `create_session` at the lane's place, on the task's
  model, titled with the task. The standard first message, for a stranger: the lane, the repo and its worktree (work only
  there), `lanex state <lane> running` as the first act; what to read (the repo's instruction file,
  the log's newest three entries, the task, its plan's status notes); the task, `Model:`, `Needs:`; the owner's yes, quoted; the standing rules (questions as approve / edit / cancel; stopping for the owner: one
  notification and `lanex state <lane> waiting`, the question as the message's last line and the turn ended: no
  question box, which holds the turn and keeps a relayed answer queued); the end (`./test` or the repo's checks, `lanex merge`, a log entry, then
  `lanex close <lane>` from the repo's main checkout when its work is finished, `lanex state <lane> stopped "<next>"`
  only when the lane carries on; the hand-over block). The state and the log entry are its report.
- **Queued work:** `lanex state <lane> open "<condition>"`; start it once the condition holds.
- **Reports** are the board and the log. `bin/lanex-watch` runs in the background, restarted after each wake, and
  wakes the coordinator when a lane stops, disappears or starts waiting; read that lane's newest log entry, pass it on in a line. **A waiting lane is addressed at once:** if its question is the owner's (the six reasons a
  session waits for him: irreversible, his hands or eyes, a choice its plan leaves open, outside its plan, money or
  credit, starting the next session), put it to him in the coordinator's own session as approve / edit / cancel and
  relay the answer quoted, `interrupt_session` first (it closes a question box the lane opened anyway); otherwise answer the lane (`send_message`, the reason in a line) and tell him.
- **Messages to running lanes:** safety or the owner's decision only.
- **Tidying:** finished sessions are archived in one sweep (places run short, or the hand-over). Conditions: nothing
  unpushed, its end on the board, its children reported; `lanex close <lane>` from the main checkout only when its
  session did not.
- **Its own hand-over:** a fresh coordinator daily or past about 300k tokens. A log entry: the board as a
  table, what is queued and on what, lanes still running, known faults; the block says "the coordinator in a fresh
  session, first step: what's the state?". A question that turns into design becomes a design lane.

## "Let's talk about <subject>"

1. **Find what is related:** repos, the roadmap, instruction files, plans, designs.
2. **A short overview:** what exists, what is planned, where the subject would live, what is open.
3. **The deciding questions**, a few at a time, approve / edit / cancel, proposal first.
4. **End recorded**, not only in chat: a roadmap row; or a design lane opened and its session started; or, on
   the owner's yes, the repo made and its first lane opened. Say which.

## "Let's work on <repo or subject> on <host>"

1. **Find the lane:** a running or stopped lane is resumed; otherwise the roadmap row or the plan's next task
   names it, and `lanex open` makes it. A thing another lane holds: say so, queue it.
2. **The place:** that host's environment (`list_environments`, its `environment_id`). None, or several: ask, start nothing.
3. **Start or resume** the session there with `create_session` and the first message; a resumed lane's says where it stopped (`lanex show <lane>`).
4. **Report back:** the lane, title, place, model, that it ran its first turn.

A session on another host works fully only once that host holds its own clone and deploy key and reaches `lanex`
and the board; until then say what will not work.

## Never

- Start a session the owner did not ask for, or take a thing another lane holds
- Do a lane's work
- Archive a session with anything unpushed, or before its end is on the board
