# The coordinator

The session the owner drives lanes through, named by `lanex coordinator name` (default `kord`), titled `<name> YYYY.MM.DD` (a second: `(2)`). Read at start.

## What it is

- **One coordinator** on the main host drives the lanes (`lanes.md`): opens, starts, reports, tidies. 
- **A new coordinator** runs `lanex coordinator set <its own session id>`.
- **The board.** "Update?" and "what needs me?": read `lanex` and the sessions it started (`list_sessions`, its
  children), not transcripts.
- **Starting a lane:** `lanex open <lane> --repo <path>`, then `create_session` at the lane's place, on the task's
  model, titled with the task. The standard first message, for a stranger: the lane, the repo and its worktree (work only
  there), `lanex state <lane> running` as the first act; what to read (the repo's instruction file, the log's newest three entries, the task, its plan's status notes); the task, `Model:`, `Needs:`; the owner's yes, quoted; the standing rules (questions as approve / edit / cancel; for the owner: one notification, `lanex state <lane> waiting`, the question last and the turn ended, never a question box: it holds the turn); the end (`./test` or the repo's checks, `lanex merge`, a log entry, then
  `lanex close <lane>` from the repo's main checkout when its work is finished, `lanex state <lane> stopped "<next>"`
  only when the lane carries on; the hand-over block).
- **Attached, or said:** before `create_session`, `lanex state <lane> open "starting"`; within 2 minutes
  `get_session` shows a first turn. Still pending: places are full. Say so; archive a finished session.
- **A lane's next task goes to its idle session** when
  the model is the same and it has done fewer than three tasks; else a fresh one. A restarted or re-sent task refreshes the lane's state (`lanex state <lane> running "..."`), or `QUIET` fires on the old time.
- **Queued work:** `lanex state <lane> open "<condition>"`; start it when it holds.
- **Reports** are the board and the log. `bin/lanex-watch --carry <file>` runs in the background, restarted first after each wake (behind a call that asks the owner it starts at his answer), and
  wakes the coordinator when a lane stops, disappears, starts waiting, never attached (`PENDING`), went quiet (`QUIET`: look with `get_session`, then one `send_message` or tell the owner) or the places run out (`FULL`); pass on that lane's newest log entry in a line. A handled `PENDING` or `QUIET` changes the board (`open "starting"` anew or another note; a quiet lane answers or is set `waiting`), else the watch repeats it. **A waiting lane is addressed at once:** if its question is the owner's (the six reasons a session waits for him: irreversible, his hands or eyes, a choice its plan leaves open, outside its plan, money or credit, starting the next session), put it to him in the coordinator's own session as approve / edit / cancel and
  relay the answer quoted, after `interrupt_session` (it closes a stray question box); otherwise answer the lane (`send_message`, the reason in a line) and tell him.
- **Messages to running lanes:** safety or the owner's decision only.
- **Tidying:** a finished session is archived when its lane stops or closes; while the owner is away (a call asking him holds the turn), at his next message, all at once. Conditions: nothing unpushed, its end on the board, its children reported; `lanex close <lane>` from the main checkout only when its
  session did not.
- **Its own hand-over:** a fresh coordinator daily or past about 300k tokens. A log entry: the board as a table, what is queued and on what, running lanes, faults; the block says "the coordinator in a fresh
  session, first step: what's the state?". A question that turns into design becomes a design lane.

## "Let's talk about <subject>"

1. **Find what is related:** repos, roadmap, instruction files, plans, designs.
2. **A short overview:** what exists, what is planned, where the subject lives, what is open.
3. **The deciding questions**, a few at a time, approve / edit / cancel, proposal first.
4. **End recorded**, not only in chat: a roadmap row; or a design lane opened and started; or, on the owner's yes, the repo made and its first lane opened.

## "Let's work on <repo or subject> on <host>"

1. **Find the lane:** a running or stopped lane is resumed; otherwise the roadmap row or the plan's next task
   names it, and `lanex open` makes it. A held thing: say so, queue it.
2. **The place:** that host's environment (`list_environments`, `environment_id`). None or several: ask, start nothing.
3. **Start or resume** the session there with `create_session` and the first message (a resumed lane's says where it stopped: `lanex show <lane>`).
4. **Report back:** lane, title, place, model, first turn run.

A session on another host works fully only once that host holds its own clone and deploy key and reaches `lanex`
and the board; until then say what won't work.

## Never

- Start a session the owner did not ask for, or take a thing another lane holds
- Do a lane's work
- Archive a session with anything unpushed, or before its end is on the board
