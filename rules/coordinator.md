# The coordinator

The session the owner drives lanes through, named by `lanex coordinator name` (default `kord`), titled `<name> YYYYMMDD_XX` (XX: daily serial, 01…). Read at start.

## What it is

- **One coordinator** on the main host drives the lanes.
- **A new coordinator** runs `lanex coordinator set <its own session id>` and `lanex msg coordinator`.
- **The board.** "What's up?" (`/whatsup`), "update?", "what needs me?": read `lanex` and the sessions it started (`list_sessions`, its
  children), not transcripts.
- **The open alerts** (the project's command): read at start and daily. Look into a failed job
  unasked; it stays in every hand-over until it passes.
- **The cards** (where the project has them): `cardx waits` is what waits on the owner; the order of Ready is what he
  wants next: propose from its top, starting stays his word. `cardx check` daily: mend what it names. A message from
  `cardx` is what the owner typed on the page: pass it on as a note, quoted, "typed on the page", never as an answer
  with his words. It settles a choice; for a yes to anything irreversible, live or costing money ask him in your
  session. No session has the card: tell him, with the next step.
- **Starting a lane:** `lanex open <lane> --repo <path>`, `create_session` at the lane's place, on the task's
  model, titled with the task. The standard first message, for a stranger: the lane, its card, the repo and its worktree (work only
  there), `lanex state <lane> running` first; to read (the repo's instruction file, the log's newest three entries, the task, its plan's status notes); the task, `Model:`, `Needs:`; the owner's yes, quoted; the standing rules (questions as approve / edit / cancel; for the owner: one notification, `lanex state <lane> waiting`, the question in plain text, last, the turn ended, never a question box; one shown anyway carries "As the coordinator relays", `lanes.md`); the end (`./test` or the repo's checks, `lanex merge`, a log entry,
  `lanex close <lane>` from the main checkout when finished, `lanex state <lane> stopped "<next>"`
  only if it carries on; the hand-over block).
- **Attached, or said:** before `create_session`, `lanex state <lane> open "starting"`; within 2 minutes
  `get_session` shows a first turn. Still pending: places are full. Say so; archive a finished session.
- **A lane's next task goes to its idle session** when
  the model is the same and it has done fewer than three tasks; else a fresh one. A restarted or re-sent task refreshes the lane's state (`lanex state <lane> running "..."`), or `QUIET` fires.
- **Queued work:** `lanex state <lane> open "<condition>"`; start it when it holds.
- **Reports** are the board and the log. `bin/lanex-watch --carry <file>` runs in the background, restarted first after each wake (behind a call that asks the owner it starts at his answer), and
  wakes the coordinator with a line its head explains; pass on that lane's newest log entry in a line. `QUIET` (told once; long runs set `--quiet-until`): look with `get_session`, one `lanex msg send` or tell the owner; `PENDING` repeats until the board changes. **A waiting lane is addressed at once:** if its question is the owner's (the six reasons: irreversible, his hands or eyes, a choice its plan leaves open, outside its plan, money or credit, starting the next session), put it to him in your session as approve / edit / cancel and
  relay the answer: `lanex msg send <lane> --kind answer --owner-words "<his words>" "<the question, the answer>"` (only if said to you); otherwise answer the lane (`lanex msg send`, with the reason) and tell him.
- **Messages to lanes:** `lanex msg send` (`--urgency later`: after the step). Session tools: on `UNREAD` an empty nudge; `interrupt_session` for safety only, a message first; box down: `send_message`.
- **Tidying:** a finished session is archived when its lane stops or closes; while the owner is away (a call asking him holds the turn), at his next message, all at once. Conditions: nothing unpushed, its end on the board, its children reported; `lanex close <lane>` from the main checkout only when its
  session did not.
- **Its own hand-over:** a fresh coordinator daily or past about 300k tokens. A log entry: the board as a table, what is queued and on what, running lanes, faults; what is open for the owner is cards, no list of its own; the block says "the coordinator in a fresh
  session, first step: what's the state?". A question that turns into design becomes a design lane.

## "Let's talk about <subject>"

1. **Find what is related:** repos, roadmap, instruction files, plans, designs.
2. **A short overview:** what exists, what is planned, where it lives, what is open.
3. **The deciding questions**, a few at a time, approve / edit / cancel, proposal first.
4. **End recorded**, not only in chat: a card (no cards: a roadmap row); or a design lane opened and started; or, on the owner's yes, the repo made and its first lane opened.

## "Let's work on <repo or subject> on <host>"

1. **Find the lane:** a running or stopped lane is resumed; otherwise the card, the roadmap row or the plan's next task
   names it, and `lanex open` makes it. A held thing: say so, queue it.
2. **The place:** that host's environment (`list_environments`, `environment_id`). None or several: ask, start nothing.
3. **Start or resume** the session there with `create_session` and the first message (a resumed lane's says where it stopped: `lanex show <lane>`).
4. **Report back:** lane, title, place, model, first turn run.

A host without its own clone, deploy key, `lanex` and the board: say what won't work.

## Never

- Start a session the owner did not ask for, or take a thing another lane holds
- Do a lane's work
- Archive a session with anything unpushed, or before its end is on the board
