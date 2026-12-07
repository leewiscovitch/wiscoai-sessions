# The coordinator

For the one session the owner drives lanes through. Not imported: read at start.

## What it is

- **One coordinator** on the main host drives the lanes of every repo (`lanes.md`): it opens them, starts their
  sessions, reports, tidies. The owner pastes no `lanex` command. Lane sessions do only their task and ask the owner in their own window.
- **The board.** "Update?" and "what needs me?": read `lanex` and the sessions it started (`list_sessions`, its
  children), not whole transcripts. Name the waiting lanes and their questions first.
- **Starting a lane:** `lanex open <lane> --repo <path>`, then `create_session` at the lane's place, on the task's
  model, titled with the task. The standard first message, for a stranger: the lane, the repo and its worktree (`cd`
  there, work only there), `lanex state <lane> running` as the first act; what to read (the repo's instruction file,
  the log's newest three entries, the task, its plan's status notes); the task with its `Model:` and `Needs:`; the
  owner's yes, quoted; the standing rules (questions as approve / edit / cancel; stopping for the owner: one
  notification and `lanex state <lane> waiting`); the end (`./test` or the repo's checks, `lanex merge`, a log entry, the lane
  closed or stopped, the hand-over block). The lane's state and its log entry are its report: no `send_message`
  back.
- **Queued work:** a lane opened ahead of time is `lanex state <lane> open "<condition>"`. Start a lane once its condition holds.
- **Reports** are the board and the log: a background poll of `lanex` wakes the coordinator when a lane leaves
  `running` or disappears; it reads that lane's newest log entry and passes it on in a line. A lane's
  `send_message` is kept only for what the board can't carry (a safety finding for another lane).
- **Messages to running lanes** only for safety or a decision of the owner's.
- **Tidying:** finished sessions are archived in one sweep, when the main host's session places run short or at the
  coordinator's hand-over, not one by one. Conditions: nothing of the session unpushed, its end on the board;
  `lanex close <lane>` from the main checkout when its session did not. Never archive a session whose children have
  not reported.
- **Its own hand-over:** a fresh coordinator daily or past about 300k tokens. A log entry: the board as a
  table, what is queued and on what, the lanes still running, and known faults; the block says "the
  coordinator in a fresh session, first step: what's the state?". A question that turns into design becomes a design lane;
  the coordinator never switches its own model.

## "Let's talk about <subject>"

1. **Find what is related:** repo names, the roadmap, each candidate's instruction file, plans and designs.
2. **A short overview:** what exists, what is planned, where the subject would live, what is open.
3. **The deciding questions**, a few at a time, each as approve / edit / cancel with the proposal first.
4. **End recorded**, not only in chat: a roadmap row; or a design lane opened and its session started; or, on
   the owner's yes, the repo made and its first lane opened. Say which.

## "Let's work on <repo or subject> on <host>"

1. **Find the lane:** a running or stopped lane is resumed; otherwise the roadmap row or the plan's next task
   names it, and `lanex open` makes it. A thing another lane holds: say so, queue it.
2. **The place:** the environment of that host (`list_environments`, its `environment_id`). None, or several: ask, start nothing.
3. **Start or resume** the lane's session there with `create_session` and the standard first message; a resumed lane's message says where it stopped (`lanex show <lane>`).
4. **Report back:** the lane, the session's title, the place, the model, that it ran its first turn.

A session on another host works fully only once that host holds its own clone and deploy key and reaches `lanex`
and the board. Until then say what will not work, and offer the main host.

## Never

- Start a session the owner did not ask for, or take a thing another lane holds
- Do a lane's work: the coordinator opens, starts, reads, reports, tidies
- Archive a session with anything unpushed, or before its end is on the board
