# A message box between sessions, in a database (design)

2026-12-14, lane `msgbus` (model fable), opened by the coordinator on the owner's yes ("Approve as is"). Design
only: nothing is built here, no host is changed. Approved by the owner on 2026-12-14 (to the coordinator, relayed
quoted: "Approve as is"). The plan comes next: steps 0 to 4 first.

This repo holds no value of any lab: "the main host" is where the coordinator and most lanes run, "the job
runner" is the host that runs `jobx`, "the database" is the adopting project's highly available PostgreSQL,
"the session program" is the program a session runs in, "the session tools" are the remote connector's
`send_message`, `interrupt_session` and the like. Examples are neutral.

## Why

Sessions talk to each other through the session tools. On 2026-12-14 that went wrong four ways:

- `send_message` raised approval prompts that held two lanes until the owner clicked
- a message sent `later` reached a lane after it had already asked the owner the thing the message answered
- a message sent `now` interrupted a lane in the middle of a running step
- a yes the owner gave the coordinator, relayed to a lane, was refused by the lane's permission check, so the
  owner was sent to each lane's own session

The owner (2026-12-14, to the coordinator):

> "I feel like session to session messaging is a little laggy/flawed...can we do something like a db in our
> environment to assist/bypass that?"

## Goals

- A message between sessions is written by a shell command and raises no approval prompt
- It reaches a working session at its next tool call, without breaking the command that runs
- It is on record: who sent it, to which lane, when it was shown, when it was acknowledged
- A sender can see that a message was not read, and then falls back to the session tools
- The owner's yes for an irreversible step is given once, in one place, and the lane that asked may act on it
- Every step of the move can be stopped at, and leaves today's way working

## Not goals

- Replacing the board, the log or the hand-over: the box carries messages, not state
- A chat between sessions: a message is short and says what to do or what was decided
- Removing the session tools: starting, archiving and interrupting a session stay theirs
- Moving the board off the main host (the `lanex` tool design does that)
- A page of its own: the owner's page is the approval page that exists

## What would make it a failure

- A message that is lost and nobody notices
- A session held or slowed at every tool call because the database is slow or down
- A yes on record that the owner did not give, or one used for another command than the one he saw
- A box that sessions fill with talk, so the one message that matters is read late

## The owner's decisions

(the owner, 2026-12-14, in the lane's session, on both proposals: "Yes to both")

1. **The box lives in the database**, with a small watcher on each host that turns a new row into a local flag
   file, so a hook at a tool call looks at a file and never waits on the network.
2. **Two kinds of yes, kept apart.** A relayed yes (the coordinator quoting the owner) is a message and counts
   for what it counts for today: routine changes. The owner's yes for an irreversible step is written only
   outside any session (the approval page, or the owner at a shell), for one exact command, and a hook of the
   managed settings lets that one command through once. This second kind is built last, after a trial on a
   throwaway guest.

## What the session program's hooks can do

Read on 2026-12-14 from the session program's documentation (`https://code.claude.com/docs/en/hooks`), for
version 2.1.337, which the main host runs. Read, not tried: step 0 of the move tries each line that the design
stands on and writes what it saw into `docs/lanex/hooks.md`.

| Wanted | What the documentation says |
|---|---|
| Text shown to the model during a turn | `PreToolUse`, `PostToolUse`, `PostToolUseFailure` and `PostToolBatch` take `additionalContext`: it is shown as a system reminder beside the tool's result, read at the model's next request. Not before the tool runs |
| Text at a turn's end | `Stop` with `decision: "block"` and a `reason` keeps the turn going with that reason. At most eight times in a row; `stop_hook_active` says the turn already goes on for a hook |
| Text at a message, a start | `UserPromptSubmit` and `SessionStart` take `additionalContext` (`SessionStart` also on a resume and after a compaction) |
| Size | each text at most 10,000 characters; more is cut to a 2,000-character look and a file's path |
| Refusing a tool call | `PreToolUse` with `permissionDecision: "deny"` and a reason, or exit 2 |
| Letting a tool call through | `PreToolUse` with `permissionDecision: "allow"` "skips the permission prompt, except for actions no mode auto-approves"; deny and ask rules still count. In auto mode an allow from a hook of the settings may skip the check; one from a skill, a command or a subagent is ignored |
| Waking an idle session | a hook with `asyncRewake: true` runs in the background and "wakes an idle session immediately" when it exits 2, its stderr shown to the model. A plain `async` hook's output waits for the next turn |
| Stopping a command that runs | nothing. A hook fires before or after a tool call, never inside one |
| Which session | every input carries `session_id` and `cwd`; the lane is found as `docs/lanex/hooks.md` "Finding the lane" says |
| Cost of a hook | hooks of one event run side by side; a command hook's limit is its `timeout` |

Seen on the main host on 2026-12-14, outside the documentation:

- **The session program has local messaging of its own.** The sessions of one host list each other by name and
  send text over a local socket (the built-in tools `ListAgents` and `SendMessage`, not the session tools). It
  reaches no other host and keeps no record. Whether it prompts was not tried. It is a candidate for the nudge
  (below), not for the box
- **A background command that ends wakes its session.** The coordinator's `lanex-watch` already works this way.
  It is the proven wake; `asyncRewake` is the documented one
- **Only the memory hooks are in the main host's managed settings.** The hooks of `docs/lanex/hooks.md` are
  written down and installed nowhere

## Approaches

| | The database (chosen) | Files beside the board on the main host | The session program's local messaging |
|---|---|---|---|
| Built | a database, `lanex msg`, a watcher per host, hooks | `lanex msg`, hooks | nothing, a rule |
| Other hosts | connect themselves | over SSH to the main host | not reached |
| The main host down | the box is up, the board is not | both down | down |
| A record, shown and acknowledged times | yes, and others can read it (the approval page) | yes | no |
| Its own failure | the database down: `send` fails, the sender falls back | none of its own | none |

The owner chose the database: several hosts write at once, a new row wakes a watcher without polling, and the
adopting project has such a database to use. Files beside the board would do for one host and would make every
other host's hook an SSH call. Local messaging alone fixes the prompt, perhaps, and nothing else.

## The design

### The box

One database, two tables. `lanex msg init` makes them (idempotent); the adopting project makes the database, its
roles and the way in.

**`messages`**

| Column | What |
|---|---|
| `id` | a number, rising |
| `sent` | time |
| `from_lane`, `from_session`, `from_host` | the sender (`coordinator` and `owner` are lanes' names here too) |
| `to_lane` | the lane it is for, or `coordinator` |
| `kind` | `note`, `question`, `answer`, `task`, `nudge` |
| `urgency` | `next`, `later`, `stop` |
| `body` | the text, at most 4,000 characters |
| `reply_to` | the message it answers, or empty |
| `owner_words` | on an `answer` that relays the owner: his words, quoted; else empty |
| `shown`, `shown_by`, `shown_to` | when a hook or `read` first gave it to a session, which event, which session |
| `acked`, `ack_note` | when the session said it has read and will act, and a line |
| `expires` | after it, never shown; default none |

A message is addressed to a **lane**, never to a session: a lane's session is replaced, its box is not. The
coordinator's address is the word `coordinator`, whoever holds it now.

**`approvals`** (the owner's yes, built last; below, "The owner's yes").

A trigger on `messages` and on `approvals` sends a notification (`NOTIFY`) naming the lane.

### The commands

`lanex msg` is one more program beside `lanex` (`bin/lanex-msg`, as `lanex-chain` is), reached as `lanex msg`.
It works with today's bash `lanex` and does not wait for the Go one: it asks `lanex` for the board and keeps
what it needs itself. The hooks call it directly (`lanex-msg hook <event>`); the Go `lanex` takes it in later.

```
lanex msg send <lane>|coordinator [--kind <k>] [--urgency next|later|stop] [--reply-to <id>]
               [--owner-words "<his words>"] [--wait <s>] "<text>"     prints the id
lanex msg read [<lane>] [--all]        the unshown ones (all: also shown, not acknowledged), marks them shown
lanex msg ack <id> ["<line>"]          read, and what the session does about it
lanex msg list [<lane>] [--unread] [--since <t>]     the record, one line each; marks nothing
lanex msg wait [<lane>] [--deadline <s>]             waits for an unshown message, prints it, exits
lanex msg watch                        the host's watcher (below)
lanex msg status                       can the database be reached; the watcher's age; unread per lane
```

- The sender's lane is found as `lanex` finds it (`$LANEX_LANE`, the worktree, else refused: it never guesses)
- **Which session.** The session program puts its session's id in the environment of a session's commands
  (`CLAUDE_CODE_SESSION_ID`, seen on 2026-12-14, not documented; step 0 confirms it) and in every hook's input.
  The `SessionStart` and `CwdChanged` hooks write `$LANEX_HOME/sessions/<id>` (the lane, once the session stands
  in a lane's worktree); later events and commands look there first, so a session that steps out of its worktree
  still has its lane. `from_session` and `shown_to` are that id; without one they are empty and the row says so
- **Who is the coordinator.** `lanex msg coordinator` is run once by the coordinator's session, with `lanex
  coordinator set`: it writes that session's id to `$LANEX_HOME/sessions/coordinator`. Only that session sends
  as `coordinator` and reads the coordinator's box; another one is refused (exit 1). This keeps honest sessions
  apart; it is no lock (a file a session could write), and needs to be none, because a message from the
  coordinator is a peer's word whatever it says (below, "The owner's yes")
- **Nobody sends as `owner`** through `lanex msg send`: rows from the owner are written by the gate's role or
  his shell rule only
- **No prompt.** Step 0 tries `send` with free text and with `--owner-words` in the main host's kind of session.
  If the permission check asks or balks, the managed settings get one allow rule for `lanex msg` (in
  `template/`), and the trial is run again before anything is built on it
- `send --wait <s>` returns 0 when the message was shown within that time, 4 when not: the sender knows at once
- Exit codes follow `lanex`: 0, 1 refused, 2 usage, 3 its own state (the database cannot be reached), 4 not
  shown in time
- A session's Bash call of `lanex msg` goes through the permission check as any command does; it is no
  connector's tool, so the two cases that force a prompt on the session tools do not apply
  (`2026-12-09-coord-fix-design.md`, part D)

### Shown, then acknowledged

- **Shown** is written by whatever gave the text to a session: a hook, or the session's own `read`. One update
  that only succeeds on a row not yet shown, so two hooks never show it twice
- **Acknowledged** is the session's own act, `lanex msg ack`. A `question`, a `task` and anything `stop` wants
  it; a `note` does not
- The text a hook shows ends with the line to run: `lanex msg ack <id> "<what you do about it>"`
- A shown message that wants an acknowledgement and has none is shown once more at the next turn's end and at a
  session's start (a compaction or a new session may have lost it), and then counts as unread for the sender

### Delivery

The hooks call `lanex-msg hook <event>`; it reads the hook's input, finds the lane (the session's file, else
the worktree that holds `cwd`: the lanes' worktrees are read from the board at `SessionStart` and kept in
`$LANEX_HOME/inbox/.lanes`, so no later hook asks the board, which on another host is an SSH call), and answers
within one second or not at all (its own deadline, whatever the settings' timeout).

| When | Event | What it does | Reads |
|---|---|---|---|
| a tool call has ended | `PostToolUse`, `PostToolUseFailure` | the lane's flag is there: shows `next` and `stop` messages as `additionalContext` | the flag file, then the database |
| a tool call is about to run | `PreToolUse` | a `stop` message is shown and not acknowledged: refuses the call with the message as the reason (`lanex msg` itself is let through) | the flag file |
| the turn ends | `Stop` | any unshown message, `later` included: keeps the turn going, the messages as the reason. Nothing unshown: starts the waiter (below) | the database |
| a message arrives | `UserPromptSubmit` | unshown messages as `additionalContext` | the database |
| a session starts, resumes, compacts | `SessionStart` | unshown messages, and shown ones still waiting for an acknowledgement | the database |

- **The flag** is `$LANEX_HOME/inbox/<lane>`, a file whose presence means "something for this lane". A hook at a
  tool call does one `stat`; with no flag it touches nothing else. This is why a slow or dead database never
  slows a tool call
- **The watcher** (`lanex msg watch`, a unit of the host, `template/`) listens on the database and touches the
  flag of each lane it hears; at its start, after a lost connection and every minute it asks for every lane's
  unshown messages and sets the flags from the answer, so a missed notification heals. It removes a flag when
  nothing is unshown. It writes its own time to `$LANEX_HOME/inbox/.watch` at every round
- **The watcher is dead** (`.watch` older than three minutes): the hooks at a tool call find no flag and show
  nothing, the ones at a turn's end, a message and a start still ask the database. `next` then arrives at the
  turn's end. `lanex msg status` and `lanex-watch` say so
- **A session in no lane** costs one local look per event and gets nothing
- **A subagent's events** (`agent_id` in the input) are ignored: a message is for the lane's own session

### Urgency

| | Reaches the session | For |
|---|---|---|
| `next` (default) | at its next tool call; idle: at once (the waiter) | an answer, a correction, "the host is free" |
| `later` | at its turn's end, before it goes idle | something for when the step is done: the next task, a note |
| `stop` | at its next tool call, and every further call is refused until it is acknowledged | "do not go on": a wrong target, the owner's no |

None of them breaks a command that runs. That is what went wrong with `now`: a takeover was cut in the middle.
A real interrupt stays `interrupt_session` of the session tools, for safety only, and the coordinator sends a
`stop` message first so the reason is in the box when the session comes round.

What this would have done on 2026-12-14: the answer sent `later` would have gone as `next` and been in the
lane's context before its question to the owner; the `now` message would have gone as `next` or `stop` and
waited for the running step's end; neither would have prompted.

### An idle session

A session whose turn has ended sees no hook until something starts a turn. Three ways, in this order:

1. **The waiter.** When the `Stop` hook finds nothing unshown, a background waiter runs for the lane
   (`lanex msg wait`): it sleeps on the flag and ends when a message is there, which starts a turn. Two forms,
   the trial of step 0 picks: the hook itself as `asyncRewake` (nothing for the session to remember), or a
   background command the session starts by rule before a turn that ends in a wait (proven: the coordinator's
   watch). One waiter per lane; a second one ends at once
2. **The coordinator's watch.** `lanex-watch` gains two lines: `MESSAGE coordinator: <n> unread` (wakes the
   coordinator for its own box) and `UNREAD <lane>: <id> <n> min` (a message that wants reading, not shown after
   two minutes, `--unread <s>`)
3. **The nudge.** On `UNREAD`, the coordinator sends the lane one line by the session tools or the local
   messaging: "read your box (`lanex msg read`)". The nudge carries no content and no decision, so a prompt on
   it holds nothing but the nudge, and a late one does no harm

### What the rules say

Changed with the step that makes each true, inside the rule files' word limits (`tests/rules_test.sh`).
`rules/coordinator.md` stands at its limit of 860 words and the limit stays: the new lines take the place of
the ones the box ends (the interrupt before a relayed answer, "one `send_message`" at `QUIET`, "Messages to
running lanes"); the watch's new lines are explained in `lanex-watch`'s head, not in the rule file.

- `rules/coordinator.md`: messages to lanes go by `lanex msg send`; a relayed answer is `--kind answer
  --owner-words`, `next`, with no `interrupt_session` before it (there is no question box to close when the lane
  asks by ending its turn); the session tools for a nudge and for safety
- `rules/lanes.md` "Report to": a lane reports with `lanex msg send coordinator`; a session reads its box when a
  hook shows a message and acknowledges what asks for it
- A message from another session is what it was before: a peer's word. The owner's words in it are quoted in
  `owner_words`, never retold, and a session never writes words the owner did not say (as `rules/chains.md`)

### The owner's yes

**A relayed yes** is a message: `kind answer`, `owner_words` holding his words, sent by the coordinator. The
lane's permission check weighs it as it weighs a relayed yes today. Better than today: it arrives at the next
tool call, and it is on record with its time and its words.

**The owner's own yes for an irreversible step** (built last):

1. The lane's session asks: `lanex msg approve-ask "<why>" -- <the exact command>`. A row in `approvals`: the
   lane, the session, the host, the folder, the command word for word, its hash, the reason; state `asked`. The
   lane is set `waiting`, one notification goes out
2. The owner sees it on the approval page (through `jobx gate`: `list`, `show`, `approve`, `cancel` gain these
   rows) with the command whole, or at a shell (`lanex msg approve <id> --words "<his words>"`, behind the same
   kind of rule that guards `jobx approve`). His yes writes: state `approved`, his words, where it came from, the
   time, and an end of validity (thirty minutes, `approve_minutes`)
3. A `PreToolUse` hook on the shell tool, in the **managed** settings (`lanex hook approved`): the call's command
   and folder, hashed, match a row `approved` for this lane and host, not used, not expired. It marks the row
   `used` in one update that only one caller can win, and answers `permissionDecision: "allow"` with the owner's
   words as the reason. In every other case it prints nothing, and the call goes the normal way. It never denies
4. The lane hears of the yes as a message (`answer`, written by the same act), runs the command, and it passes

- **Who may write a yes:** the database role the page's gate uses, and the owner's shell rule. The role sessions
  use (`lanex msg`'s) may insert an ask and mark `used`, nothing else on `approvals`: the grants say so, and a
  trigger refuses a change of `command` or `hash` after the insert
- **What it does not defend against:** a session on a host that holds the project's secrets could fetch the
  gate's password. That is today's trust, the same as for `jobx approve`'s rule: the managed settings deny it and
  the permission check sees it. The record makes a forged yes visible (its `from` is no page and no shell)
- **One command, once, soon:** another command, the same command twice, another lane or host, or a late run all
  go the normal way, which is a refusal or a prompt
- **The database down:** the hook prints nothing; nothing is allowed that was not before
- **Not for:** a `tofu` apply or anything a chain covers. Work with a plan runs as a chain (`rules/chains.md`);
  this is for the one-off step in a lane's session
- **The trial decides.** Step 6 first proves on a throwaway guest that an allow from a managed hook passes the
  permission check in the main host's kind of session (auto mode, under the session server). If it does not,
  this part is not built and irreversible steps stay as today

### Failures

| What | Then |
|---|---|
| The database cannot be reached at `send` | exit 3 at once (a three-second connect limit); the sender uses `send_message` and says why in a line |
| The database cannot be reached by a hook | the hook prints nothing and exits 0 within its second; the session works on |
| The watcher is dead | `next` arrives at the turn's end; `status` and `lanex-watch` name it (`WATCHER <host>: <n> min`) |
| A message not shown in time | `send --wait` exits 4; `UNREAD` wakes the coordinator; the nudge |
| Shown, then lost to a compaction | shown again at `SessionStart` while it waits for its acknowledgement |
| A lane with no session | the message waits; the next session's `SessionStart` shows it. `send` warns when the board says the lane is `stopped` or unknown |
| A hook's text too long | bodies are capped at 4,000 characters; more than 8,000 in one showing: the oldest first, the rest "and <n> more: `lanex msg read`" |
| Two sessions in one lane | the first to mark a row shown has it; the other sees nothing (one writer per worktree is the rule) |
| The main host down | the box answers; sessions elsewhere send and read; lanes of the main host have no session until it is back |
| The hooks missing on a host | `lanex msg read` by hand works; the sender sees `UNREAD` |

**The way back.** `send_message` is never removed and needs nothing of this. Each step of the move is a setting
or a rule line: taking the hooks out of the managed settings, or the rule line back, is the whole return. The
box's rows stay as a record.

### Kept portable

- The database's address is a setting, never in this repo: `$LANEX_HOME/msg.conf` names a PostgreSQL service
  (`service=<name>`), the client's own files hold the host, the certificate check and the password
- With no `msg.conf`, `lanex msg` says "no box here" (exit 3) and every hook is silent: a project that does not
  adopt the box changes nothing
- PostgreSQL only. The adopting project makes the database, two roles (sessions, the gate), the units and the
  managed settings' lines from `template/`

## The move, in small steps

Each ends with the old way still working. Models as `rules/models.md`.

**Two plans, as for `jobx`.** This repo's plan holds the tool, its tests and `template/`. The adopting
project's plan holds its side (the database and roles, `msg.conf`, the unit, the managed settings, the trials on
its hosts) and names this repo's commits. **Step 0 is a gate:** steps 1 to 4 are planned now, the waiter's form
and the nudge's tool are filled in from step 0's record before step 3 is begun, and a trial that fails on a
line the design stands on (text at `PostToolUse`, `Stop` with `block`) stops the plan for a new look.

| Step | What | Proves |
|---|---|---|
| 0 | **Trials by hand**, no build: `additionalContext` at `PostToolUse` in a session under the session server; `Stop` with `block`; `asyncRewake` waking an idle session; a background waiter; whether the local `SendMessage` prompts. Written into `docs/lanex/hooks.md` | which waiter, which nudge; whether the design stands |
| 1 | **The box and the commands**: the tables, `lanex msg send, read, ack, list, status`; tests against a throwaway PostgreSQL. The adopting project: the database, the role, `msg.conf` on its hosts | sessions can use it by hand, beside `send_message` |
| 2 | **The watcher and the showing hooks** (`SessionStart`, `UserPromptSubmit`, `Stop`, `PostToolUse`), in `template/hooks-settings.json`; the adopting project's managed settings; one lane as the trial, then all | a message arrives unasked, with no prompt |
| 3 | **The idle session**: the waiter, `lanex-watch`'s `MESSAGE`, `UNREAD`, `WATCHER`; `send --wait` | nothing waits unseen |
| 4 | **The rules**: the coordinator and the lanes send through the box; the session tools for nudges and safety | the four faults of 2026-12-14 gone in a day's use |
| 5 | **`stop`**: the `PreToolUse` refusal | a lane can be held without an interrupt |
| 6 | **The owner's yes**: the trial on a throwaway guest first; then `approvals`, the ask, the page's rows, the managed hook | one yes on one page for a lane's one-off irreversible step |

After step 4 the owner looks at a few days' record (`lanex msg list`) before 5 and 6 are planned in detail.

## Calls made here, not the owner's words

- A message is for a lane, not a session; the coordinator is an address
- Three urgencies, none of which breaks a running command; `interrupt_session` stays the only interrupt
- Shown and acknowledged are two times; only some kinds want the second
- The hooks at a tool call read only the flag; the others read the database, under one second
- `lanex msg` is a program of its own beside `lanex`, and its settings name a PostgreSQL service, no address
- The nudge is empty of content on purpose
- A relayed yes gains no new weight by being in the box
- The owner's yes is for one exact command, once, thirty minutes, and its hook never denies
- A body is at most 4,000 characters
- `lanex msg` works with today's bash `lanex`; the session's id comes from the environment; the coordinator is
  marked by a file, an honest mark and no lock
- `rules/coordinator.md` keeps its 860 words; two plans, step 0 a gate
- No page of its own, no message from the owner's phone into a lane (the connector of the roadmap could read the
  box later)

## Left to the builder

- The language of `bin/lanex-msg` (bash with the `psql` client, or Python with the same client: no library
  beyond the standard one) and how the Go `lanex` takes it over
- The SQL itself: types, indexes, the trigger, the grants
- How the tests get a PostgreSQL (a throwaway cluster in a temporary folder when the server's programs are
  there; skipped with a line when not)
- How the watcher keeps its connection (a long `psql` with `LISTEN`, or a loop)
- The words of the texts a hook shows
- How long rows are kept (a proposal: for good; they are small)

## What comes after

- The plan (`docs/superpowers/plans/`), steps 0 to 4 first
- The lanes' questions to the owner as rows too, so the approval page shows every lane that waits
- The roadmap's connector reading the box
