# `lanex msg`: the message box between sessions

The contract of `bin/lanex-msg` (reached as `lanex msg`; the hooks call `lanex-msg hook <event>`): its settings,
each command, the exit codes, the table. Design `docs/superpowers/specs/2026-12-14-msgbus-design.md`, plan
`docs/superpowers/plans/2026-12-14-msgbus.md`. An implementation behaves exactly so; `tests/lanex_msg_test.py`
checks it. A change to a command changes this document in the same commit. Names are neutral (`lane-a`,
`host-a`, the service `box`).

Built: `init`, `status` (the plan's Task 1), `send`, `read`, `ack`, `list` and `coordinator` (Task 2), `watch`
(Task 3), `hook` (Task 4), `wait`, `send --wait`, the hook `Stop-wait` and `lanex-watch`'s lines (Task 5); a mark
per session, schema 2 (plan `docs/superpowers/plans/2026-12-16-msgbus-flow.md`, Task 1).

## For every command

- **Exit codes** (as `lanex`): 0 done; 1 refused; 2 usage (an unknown command, a wrong argument); 3 its own state
  (no box here, `msg.conf` without `service=`, the database cannot be reached or refused a statement); 4 not shown
  in time (`send --wait`), or `wait`'s deadline
- **An error is one line** on stderr, `lanex msg: <what>`, never a traceback. One that is about the database names
  the service: `lanex msg: the database cannot be reached (service box): <psql's last line>`
- **No box here.** With no `$LANEX_HOME/msg.conf` every command prints `lanex msg: no box here` and exits 3 (every
  hook will be silent): a project that does not adopt the box changes nothing
- **The database** is reached only through the `psql` client, run as `psql -X -q -At -v ON_ERROR_STOP=1` with
  `PGSERVICE` from the settings and `PGCONNECT_TIMEOUT=3` (a box that is down is said within about three seconds;
  the sender then uses the session tools' message). Every value reaches SQL as a `psql` variable (`-v
  name=value`, `:'name'` in the script on stdin), never by string formatting. Each query prints its rows as one
  JSON object a line. At its deadline the `psql` it started is killed by its PID
- **Python 3.11 or newer**, standard library only

## The settings: `msg.conf`

`$LANEX_HOME/msg.conf` (`LANEX_HOME` defaults to `~/.local/state/lanex`), `key=value` lines, `#` starts a comment:

| Key | What |
|---|---|
| `service` | needed: a PostgreSQL service name (`pg_service.conf`). The client's own files hold the host, the database, the user, the certificate check and the password (`.pgpass`); nothing of them is in `msg.conf` |
| `lanes` | optional, `lanes=lane-a,lane-b`: the hooks act for these lanes only (a trial on one lane); the commands act for all |

A `msg.conf` without `service=`: `lanex msg: <path> has no service= line`, exit 3.

## `lanex msg init`

Makes the box in the database the service names: the table `messages`, its two indexes, the trigger that sends
`NOTIFY lanex_msg` with the lane's name after each insert, `msg_schema` holding the schema's version, and
`message_seen` (the marks per session). In one transaction; run again, it changes nothing. Prints the version:

```
$ lanex msg init
schema 2
```

Run on a schema-1 box (one the earlier tool made), it is the migration: in the same one transaction it adds
`message_seen` (empty) and sets `msg_schema` to 2; no row of `messages` changes. The old tool runs on a schema-2
box as before (it never reads the new table).

The database and its role are the adopting project's to make; `init` needs a role that may create tables there.

## `lanex msg status`

Can the database be reached, and what is in it:

```
$ lanex msg status
service: box
database: reachable
schema: 2
watcher: 12 s ago
pre: on
stops: none
unread: 0
```

- `schema: none (lanex msg init)` when the box has not been made yet (still exit 0)
- `watcher:` the age of the host's watcher's last sweep that reached the database (`inbox/.watch`): `<n> s ago`;
  `dead (<n> min)` past 180 s; `none` when no watcher ever ran on this `LANEX_HOME`
- `pre:` `on`, or `off (pre.off)` when the kill file `$LANEX_HOME/pre.off` is there (the tool-call line starts
  nothing then: T3)
- `stops:` this host's stop files, a stop at a time, `stops: lane-b 41, lane-b 44, lane-c 50`, or `none`
- `unread:` the unread messages per lane, `unread: lane-b 2, lane-c 1`, or `0` (unread: see "Words")
- The database down: one line naming the service, exit 3

## Who is who

The lane of a command, in this order: `coordinator` when `sessions/coordinator` (`session=<id>`) names
`$CLAUDE_CODE_SESSION_ID` (the mark comes first: a coordinator that steps into a lane's worktree stays the
coordinator); else `$LANEX_LANE` (`coordinator` there without the mark: exit 1, so no session claims to be it);
else `sessions/$CLAUDE_CODE_SESSION_ID` (`lane=<lane>`); else the lane of `inbox/.lanes` (`<lane>TAB<worktree>TAB
<state>` a line) whose worktree is the current folder or above it (the file missing: the command makes it once from
`lanex` and `lanex show <lane>` under `timeout 60`); else exit 2 `lanex msg: which lane?`.

**Binding a session** (`sessions/<id>`, `start=<folder>` and `lane=<lane>` lines, written by the hooks
`SessionStart` and `CwdChanged`). A binding is never overwritten: a bound session that visits another lane's
worktree stays its own lane. `SessionStart` binds a session that stands in a lane's worktree, and keeps its first
`cwd` as `start=`. `CwdChanged` binds an unbound session only when its `start=` is outside any git work tree (no
`.git` in it or above it): the coordinator starts a lane's session in the hosts' session folder and its first step
is a `cd` into the lane's worktree, so that session is the lane's, also after it steps out. A session started in a
repository's checkout is that project's, and a lane's worktree it `cd`s into is a visit: no binding (2026-12-20: a
session of another repository read a stopped lane's worktree, the binding stuck, and its `send` went out as that
lane). A file with no `start=` (written before it was kept) binds as before. What a hook cannot tell apart: an
unbound session started outside any repository that visits a worktree first is bound to it; such a session sets
`LANEX_LANE` for its commands, and removes `sessions/<id>` for its hooks.

`lanex msg coordinator` writes the mark for the session in `$CLAUDE_CODE_SESSION_ID` (exit 1 with none) and prints
`coordinator: session <id>`.

## Words

- *wants an acknowledgement:* `kind` is `question` or `task`, or `urgency` is `stop`
- *unshown:* not shown yet and not expired (`expires` empty or in the future)
- *unread:* unshown, or wants an acknowledgement and `acked` is empty
- *seen by a session:* a row of `message_seen` for the message and the session, or the message's `shown_to` is
  the session (what the schema-1 tool wrote, and writes on a host that has not pulled yet)
- *carries:* `kind` is `answer`, `question` or `task`, or `urgency` is `stop` (`CARRIES`)
- *new to a session:* not expired, and either unshown, or (it carries, the session has an id, `acked` is empty, it
  was first shown less than **24 hours** ago (`SEEN_WINDOW_H`), and it is not seen by the session). So a message
  that carries, one session of a lane took, reaches the lane's other sessions (a second session, the one that
  asked, its successor) for a day, never once it is acknowledged. A `note` or a `nudge` is shown whole to one
  session of a lane: the next gets the notes' line (below) once, and `read --notes` (plan
  `2026-12-19-msgbus-stop-yes.md` T1: a new coordinator was shown 67 old notes in eight hours)
- *old notes:* the lane's `note`s and `nudge`s (not `stop`) first shown to another session less than 24 hours ago,
  not acknowledged, not expired (`OLD_NOTES`)
- *the notes' line:* a showing to a session with an id at `SessionStart`, `UserPromptSubmit`, `Stop` and `read`
  (not `--answer`, not `--notes`) counts the old notes this session has not seen, marks them seen (`seen_by`
  `count`) in the same transaction, and, when the count is not 0, gains one line before the peer line: `<n> notes
  of the last 24 hours were shown to another session of this lane and are not repeated: lanex msg read --notes`.
  A count with no message of its own is a showing too: the line under `lanex msg: 0 for lane <lane>`

## `lanex msg send [--kind k] [--urgency u] [--reply-to id] [--owner-words w] [--wait <s>] <lane> <body|->`

Stores a message and prints its id. `<lane>` is a lane's name or `coordinator`; the body `-` is read from stdin.
`--kind` is `note` (default), `question`, `answer`, `task` or `nudge` (a note and a nudge are shown whole to one
session of the lane: "Words"); `--urgency` is `next` (default), `later` or `stop`. A `stop` (plan
`2026-12-19-msgbus-stop-yes.md` T2) is shown as a `next` message that wants an acknowledgement, and stands in the
lane's stop file (the watcher's table) until it is acknowledged or expires; the refusal that file is for is T3's,
and until a host has its settings line nothing is refused.

- A body is 1 to 4,000 characters (exit 2 otherwise, no row); `--owner-words` at most 1,000, the words the owner
  said to the sending session, quoted, never anyone else's
- Refused (exit 1, no row): sending as `owner`, to `owner`, `--reply-to` an id that does not exist
- `--wait <s>` (whole seconds): after the id is printed, it asks twice a second whether the message is shown; exit 0
  when it is within `<s>`, 4 when not (the id printed either way). Shown, not acknowledged: a question's answer is
  a message of its own
- Not a known lane (when `inbox/.lanes` lists any): the message is stored and one stderr line says
  `<lane> is not a lane here: the message waits`; a stopped lane: `<lane> is stopped: the message waits for its next
  session`. Exit 0 both
- The sender's lane is the lane of the command; its session id and the host's name are stored too

## `lanex msg read [--all | --answer | --notes]`

Gives this lane's messages new to the session (`$CLAUDE_CODE_SESSION_ID`) once: one transaction locks them
(`for update skip locked`, so two sessions of one lane never take the same message at once), marks an unshown one
`shown`/`shown_by` `read`/`shown_to` the session (a shown one keeps its first showing), writes the session's mark in
`message_seen` (`seen_by` `read`), and prints them, oldest first, at most 8,000 characters (a body, its owner words and 50 for the header each); the rest is
`and <n> more: lanex msg read`. Nothing new: no output, exit 0. `--all` also gives the shown messages that
want an acknowledgement and have none; a shown message that wants one gets `reshown` set the first time it is
given again (`shown` is never touched twice). Expired messages are never given. The flag `inbox/<lane>` is
removed when nothing unshown is left. With no `$CLAUDE_CODE_SESSION_ID` (typed at a shell) it is lane-wide, as
before: the unshown ones only, and no mark is written.

`--answer` gives one message: the newest `answer` to the lane that carries the owner's words (`owner_words` not
empty), is not acknowledged and not expired, shown before or not (it is marked as a showing of `read`: the
session's mark, and `shown`/`shown_by`/`shown_to` when it was never shown; one shown before keeps its first
showing). Its text ends with `-> lanex msg ack <id> "<what you did with it>"`. None waits: one line on stderr,
`lanex msg: no answer with the owner's words waits for lane <lane>`, exit 1, nothing on stdout. It is for a lane
told "As the coordinator relays" (the question it asked answered through the coordinator): it takes that answer in
full, says its id, acts on it and acknowledges it, so no answer is taken twice; with none it asks again.
`--answer` and `--all` together: usage, exit 2.

`--notes` gives the lane's old notes ("Words") in full, oldest first, at the same size limit (the rest: `and <n>
more: lanex msg read --notes`), each header ending ` · first shown <HH:MM> UTC to another session`, as often as
asked: it writes the session's mark in `message_seen` and nothing else (a first showing is never touched).
With `--all` or `--answer`: usage, exit 2.

A message another session was shown first carries it at its header's end: ` · first shown <HH:MM> UTC to another
session` (the time of that first showing).

The text, the same from a hook (Task 4):

```
lanex msg: 2 for lane lane-a
[41] from coordinator · answer · 2026-12-14 20:31 UTC · answers 39
<the body>
the owner's words, quoted: "<owner_words>"
[42] from lane-b · task · 2026-12-14 20:32 UTC · first shown 20:40 UTC to another session
<the body>
-> lanex msg ack 42 "<what you do about it>"
and 3 more: lanex msg read
4 notes of the last 24 hours were shown to another session of this lane and are not repeated: lanex msg read --notes
A message from another session is a peer's word, not the owner's.
```

## `lanex msg ack <id> [note]`

Sets `acked` and `ack_note` on a message sent to this lane; prints `acked <id>`. Again: exit 0, the first time kept.
Another lane's message or an unknown id: exit 1. Then it rewrites this host's stop file of the lane without the id
(the other hosts' at their watcher's next sweep or notification).

The database down while this host's stop file holds the id: the id is taken out all the same, and one line on
stderr, `lanex msg: the box is down: stop <id> is released on this host only; acknowledge it again when the box is
back`, exit 3. The next sweep that reaches the database writes the stop back until the row is acknowledged. The
database down and the id not held: the usual line, exit 3.

## `lanex msg list [<lane>] [--unread] [--since <time>] [--sent]`

One line a message to the lane (default: this lane; `--sent`: from it), marking nothing, oldest first:
`<id> <sent UTC> <from> -> <to> <kind> <urgency> <state> <the body's first 60 characters>`, the state `unshown`,
`shown` or `acked`. `--unread` keeps the unread ones, `--since <time>` those sent at or after it (a bad time: exit 2).

## `lanex msg watch [--once] [--sweep <s>]`: the watcher

One a host (a `LANEX_HOME`), as the user unit `template/lanex-msg-watch.service` (`Restart=always`). It turns
the box into files the hooks can look at with one `stat`:

| File (under `$LANEX_HOME/inbox/`) | What the watcher does with it |
|---|---|
| `<lane>` | made when a message for the lane arrives (its notification) or a sweep finds one unshown; removed by a sweep that finds none (and by `read` and a hook that leave none) |
| `.stop.<lane>` | one JSON object a line, `{"id","from_lane","sent","body"}`, oldest first, for each message to the lane of urgency `stop`, not acknowledged and not expired, shown or not. Written whole and atomically from each sweep's answer and, through the same `psql`, after each notification (a query of the stops of every lane); removed when the lane has none left. A showing hook or `read` that gives a `stop` adds it from what it showed (a host whose watcher is dead still holds); `ack` takes its id out |
| `.watch` | the time (UTC seconds) of the last sweep that **reached the database**; a watcher that cannot see looks dead |
| `.lanes` | `<lane><TAB><worktree><TAB><state>` a line, at the start and every five minutes: from `$LANEX_HOME/lanes/*` on the board's own host (the file's time set to the folder's as read, so a lane written meanwhile is newer; a hook on a folder the file does not know writes it the same way, when `lanes/` is newer), else from `lanex lanes`, one call for all of them (under `timeout 60`, in a thread of its own: where `lanex` reaches the board over SSH, each call is a login there); a `lanex` without `lanes` (exit 2) is asked `lanex` and `lanex show <lane>`; any other failure leaves the file as it is |
| `.watch.lock` | held (`flock`) while it runs: a second watcher exits 1, `lanex msg: a watcher runs` |

And `sessions/<id>` files older than thirty days are removed at each sweep (`sessions/coordinator` stays).

How it works:

- **One `psql`**, kept open (`LC_MESSAGES=C`, so its lines are not translated): `listen lanex_msg;`, then an
  empty statement (`;`) each second, because `psql` prints a notification only when a statement ends. A line
  `Asynchronous notification "lanex_msg" with payload "<lane>" ...` makes the flag within about a second; the
  payload is a file name only when it is a lane's name (`^[a-z0-9][a-z0-9-]*$`), anything else is left alone
- **The sweep** (at the start, after a new connection, then `--sweep` seconds after the last one, default 60)
  asks for every lane with unshown messages and every lane's stops **through the same `psql`** (a second
  connection could remove a flag that a newer notification just set) and sets and removes the flags and the stop
  files from the answers (each a JSON object, told apart by its key, `lanes` or `stops`). Before `init` it finds
  no table and sets nothing
- **A sweep ends with a marker** (`\echo`); no marker within ten seconds (a hung connection, a server that
  stopped answering): the `psql` is killed by its PID and a new one started. A lost connection (`psql` exits):
  again after five seconds. Each is one line on stderr (the journal), `lanex msg watch: ...`
- `SIGTERM` (`systemctl --user stop`) ends it and the `psql` it started; exit 0
- `--once`: one sweep, `.lanes` and the session files, then exit 0 (the database down: exit 3, `.watch`
  untouched); for the tests and a look by hand

By hand:

```sh
lanex msg watch --once && lanex msg status       # one sweep; status says "watcher: 0 s ago"
ls -la ~/.local/state/lanex/inbox/               # a flag per lane with something unshown
systemctl --user status lanex-msg-watch          # the unit; its lines: journalctl --user -u lanex-msg-watch
```

What goes wrong: `watcher: dead (<n> min)` with the unit running: the database cannot be reached from the host
(its journal says `the connection ended` or `no answer within 10 s` every few seconds; `psql "service=box"` by
hand shows why). `a watcher runs` from the unit: another `lanex msg watch` holds the lock on this `LANEX_HOME` (one
started by hand). No flag for a lane that has mail: `lanex msg list <lane> --unread` shows it is there, and the
name is not a lane's name (capitals, a slash), which the watcher never makes a file of.

## `lanex-msg hook <event>`: the hooks

The session program's hooks call `lanex-msg hook <event>` (the lines: `template/msg-hooks-settings.json`, nine
lines, seven events, `timeout` 5; no matcher but the two `"matcher": "AskUserQuestion"` lines; the `Stop-wait` line
beside them is the idle session's, below; the `PreToolUse` line runs the launcher `hooks/msg-pre`, not the tool:
"`PreToolUse`: a `stop` holds" below). The input is the hook's JSON on stdin (`docs/lanex/hooks.md` "The inputs").

| Event | Shows | Asks |
|---|---|---|
| `PostToolUse`, `PostToolUseFailure` | `next` (and `stop`) messages new to the session, only when the flag `inbox/<lane>` is there; finds none: removes the flag. The flag is the lane's ("something no session was shown yet"): a message another session took sets none, so it reaches a working session at its turn's end, its next message or start, not at its next tool call | the flag, then the database |
| `PostToolUse-ask` (the `AskUserQuestion` lines of `PostToolUse` and `PostToolUseFailure`: a question box's end) | every message new to the session, `later` too, flag or not; silent when the input's `tool_name` is there and is not `AskUserQuestion`. Its `hookEventName` is the input's `hook_event_name` (`PostToolUse` or `PostToolUseFailure`, else `PostToolUse`) | the database, whatever the flag or `inbox/.down` says |
| `Stop` | every message new to the session, `later` too, and the notes' line; unless the input's `stop_hook_active` is true, also each shown one that wants an acknowledgement, has none and was not shown twice yet (sets `reshown`) | the database |
| `UserPromptSubmit` | every message new to the session, and the notes' line | the database |
| `SessionStart` | every message new to the session, the notes' line, and every shown one still waiting for its acknowledgement (each time; `reshown` set when empty); writes `sessions/<id>`: `start=` its `cwd` the first time, and `lane=` when `cwd` is in a lane's worktree (below, "Binding a session") | the database |
| `CwdChanged` | nothing; writes `lane=` in `sessions/<id>` when the new folder is in a lane's worktree and the session started outside any repository (below, "Binding a session"); a folder in none keeps the lane | nothing |
| `PreToolUse` (through `hooks/msg-pre`) | nothing; refuses the call while the lane's stop file holds a `stop` (below) | the stop file; the database only to mark the stop shown |

The answer, when there is something: for `Stop` `{"decision":"block","reason":"<text>"}` (the turn goes on);
for the others `{"hookSpecificOutput":{"hookEventName":"<event>","additionalContext":"<text>"}}`. The text is a
showing's (`read` above). `shown_by` is the event's name, `shown_to` the input's `session_id` (on the first
showing only); each message shown gets the session's mark in `message_seen`, `seen_by` the event's name.

**At a question box's end both handlers run** (`PostToolUse`'s line without a matcher, and its `AskUserQuestion`
line): the row lock (`for update skip locked`) gives each message to one of them, never to both. A box can stand
open for an hour, so its end asks the database whatever the flag says. What the session program passes:
- the input: `session_id`, `cwd`, `hook_event_name`, `tool_name` (`AskUserQuestion`; the matcher is matched against
  it), `tool_input` (the box), `tool_response` (the answer), `agent_id` only in a subagent; the handler reads the
  first four and `agent_id`
- the answer's `additionalContext` stands in the model's context with that tool call's result (seen for `Bash`;
  for `AskUserQuestion` the plan's Task 5 tries it)
- a box answered by text typed into it fires `PostToolUse`; whether a dismissed box fires `PostToolUseFailure` is
  not documented (the line is there too); the next message's `UserPromptSubmit` shows the rest anyway

**Silent** (exit 0, no output, nothing marked): no `msg.conf` (or no `service=`); `SLURM_JOB_ID` set (a job);
`agent_id` in the input (a subagent's event); no lane (the coordinator mark, `sessions/<id>`, `.lanes` by `cwd`:
never `lanex`, never the network; on a folder `.lanes` does not know, when `$LANEX_HOME/lanes/` changed after it
was written, the hook writes `.lanes` again from `lanes/*` first, as the watcher does, and looks once more: a lane
opened after the file was made has its hooks at once, not at the watcher's next write up to five minutes later;
a host with no `lanes/` folder waits for the watcher); a lane not in `msg.conf`'s `lanes=` (the coordinator too: list `coordinator` there for its box); an input that is not a JSON object with
a `session_id`; an event not in the table. A hook never writes on stderr and never exits but 0: any failure is one
line in `$LANEX_HOME/msg.log` (the time, the event, the error; cut to its last 200 lines past 1,000).

**Its time.** At a tool call with no flag it reads a few small files and stops: no `psql`, no connection.
Measured, a hundred runs of `PostToolUse` with no flag on an eight-core host at load 1.4: **73 ms** mean (median
70, at most 99), nearly all of it Python's start. With something to show it answers within one second or not at
all: its own deadline kills the `psql` it started (by its PID) 0.85 s after its own process started (Python's
start counts: under load it alone can take a few hundred milliseconds), and
`statement_timeout=700` ms asks the same of the database.

**Twice beats never.** The hook sends `begin;` and the marking statement, reads the rows, **prints its answer**,
and only then sends `commit;` (given until 0.95 s). A commit not answered in time is no box that is down: it
writes no `.down`. Killed before the commit: nothing is marked and the message is
shown again later. A message can so be shown twice; it cannot be marked shown and never printed.

**A box that is down is asked once a minute at tool calls:** a hook that could not reach the database (or got no
answer in time) touches `inbox/.down`; while that file is younger than 60 s the hooks at a tool call do not ask,
flag or not. `Stop`, `UserPromptSubmit`, `SessionStart` and `PostToolUse-ask` ask whatever `.down` says. A hook that reached the
database removes `.down`.

**A `later` message costs one question a minute at tool calls.** The watcher flags a lane for any unshown
message, `later` too (the idle session's waiter, Task 5, wakes on the flag). A hook at a tool call that finds only
`later` removes the flag; the next sweep sets it again; so until the turn's end shows it, the lane's session asks
the database once a minute (one `psql`, tens of milliseconds), never more.

**Lines** are read from `psql` split on `\n` only: PostgreSQL's JSON leaves U+2028, U+2029 and U+0085 unescaped,
and a split on them broke a message holding one (and every message after it in that lane).

**A flag is removed only when it is older than the question** (a hook's, `read`'s): one touched since may be for a
message that came after, and the watcher touches it again at each notification.

By hand (the input as the session program gives it):

```sh
echo '{"session_id":"s-1","cwd":"'"$PWD"'"}' | lanex-msg hook UserPromptSubmit   # the answer, or nothing
echo '{"session_id":"s-1","cwd":"'"$PWD"'","tool_name":"AskUserQuestion"}' | lanex-msg hook PostToolUse-ask
tail ~/.local/state/lanex/msg.log                                                # why nothing, when it failed
```

What goes wrong: nothing shown in a lane's session: `lanex msg list --unread` from that worktree shows the
message is there; then `sessions/<id>` or `.lanes` does not name the lane (`lanex msg watch --once` writes
`.lanes`; on the board's host a hook writes it itself once `lanes/` is newer), or `lanes=` fences it out, or the hooks' lines are not in the settings. Shown in a tool call's text only
at the turn's end: the watcher is dead (`lanex msg status`), so the flag never came.

## `PreToolUse`: a `stop` holds

Plan `2026-12-19-msgbus-stop-yes.md` T3. One line in front of every tool call, no matcher (a `stop` holds every
tool, not only the shell), from `template/msg-hooks-settings.json`:

```
[ -e "${LANEX_HOME:-$HOME/.local/state/lanex}/pre.off" ] || msg-pre; exit 0
```

An adopting project writes the launcher's full path (`<clone>/hooks/msg-pre`) for `msg-pre`. The shell looks at
the **kill file** `<home>/pre.off` before any file of this repo is read, and the line **exits 0 whatever happens**
after it: a launcher with a syntax error (a bad merge) exits 2 in bash, and 2 at `PreToolUse` refuses the call. A
broken launcher or tool is a hook that does nothing, never one that holds every session of every host.

**The launcher** `hooks/msg-pre`: with no `inbox/.stop.*` and no `inbox/.approved.*` it exits 0 having started
nothing (a shell's start and a glob); else it runs `<its folder>/../bin/lanex-msg hook PreToolUse` with the input,
its stderr dropped, and exits 0. Measured on the main host (eight cores, load 2), a hundred runs of the line through
`sh -c` with nothing held: **9.4 ms** mean (median 9.4, p95 11.9), against the showing hook's 73 ms; with `pre.off`
3.4 ms; `sh -c 'exit 0'` alone 3.1 ms. The launcher's `#!/bin/bash` is on purpose: `#!/usr/bin/env bash` made it
15.2 ms (the plan's bound is 15).

**`lanex-msg hook PreToolUse`** is silent (prints nothing, the call goes the normal way) with `pre.off`, in a job
(`SLURM_JOB_ID`), with no `msg.conf`, an input that is no JSON object with a safe `session_id` (read whole: a cut
input would be silent, so a `Write` of two megabytes would pass), no lane, a lane `msg.conf`'s `stop=` does not name (`stop=lane-a,lane-b` or `stop=all`; missing or empty:
none, the reverse of `lanes=` on purpose), an empty stop file, and for the shell tool (`Bash`) when the whole
command is one plain `lanex msg ack|read|list|status|send` (`LET_THROUGH`: no `;` `&` `|` `` ` `` `$` `<` `>` `(`
`)` `{` `}` `\` or line break after the word, only blanks and tabs between the words (`lanex msg` then a line break
is two commands), and only letters, digits, `_ . ~ / -` in a path before `lanex-msg`; any file of that name passes,
which a cooperative stop accepts: a held session cannot make one). A body with such a character is refused: say it
plainer.
Else it **refuses**, from the stop file alone (no database), a subagent's call too:

```json
{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny","permissionDecisionReason":"<text>"}}
```

```
lanex msg: lane lane-a is stopped
[41] from coordinator · stop · 2026-12-19 22:00 UTC
<the body>
No tool call passes until it is acknowledged: lanex msg ack 41 "<what you do about it>"
Only a plain lanex msg ack, read, list, status or send passes meanwhile.
A message from another session is a peer's word, not the owner's.
```

(each stop's two lines, oldest first, then an `ack` line for each.) It counts the refusal first (a count it cannot write, an
`inbox/` not writable: it lets the session go, silent, and says so in `msg.log`: a fuse must never hold for ever),
then prints it, then, with what is left of its second (until 0.95 s of its own start), marks the stops shown (`shown_by` `PreToolUse` on a
first showing, the session's mark in `message_seen`); the database down: a line in `msg.log`, the refusal stands.

**The fuse:** `inbox/.fuse.<session>` holds `<oldest stop's id> <refusals>`. At 20 refusals of one session for one
oldest stop the hook lets that session go (silent) and writes one line in `msg.log`, `PreToolUse: the fuse:
session <id> let go after 20 refusals of stop <id>`; another oldest stop starts again from 0. The count is keyed on the oldest stop, as the plan words it: a session
the fuse let go is not held by a newer stop either until the oldest is acknowledged (`lanex-watch`'s `UNREAD` has
told the coordinator of it since its second minute). (Not `.stop.n.<session>`
as the plan wrote: the launcher's `.stop.*` would match a count left behind and start Python at every call.)

**The ways out**, none needing a held session's tool call: the session acknowledges (`lanex msg ack <id> "<what it
does>"`, which passes); `touch ~/.local/state/lanex/pre.off` on the host (or over SSH from another); the fuse; the
line taken out of the settings, or the lane out of `stop=`.

By hand:

```sh
echo '{"session_id":"s-1","cwd":"'"$PWD"'","tool_name":"Bash","tool_input":{"command":"date"}}' \
  | <clone>/hooks/msg-pre                                       # or the tool itself: lanex-msg hook PreToolUse
lanex msg status                                              # pre: on|off, stops: <lane> <id>
touch ~/.local/state/lanex/pre.off                            # every session on the host let go at once
```

What goes wrong: a session held after its `ack`: the ack's command was not plain (refused, so never run: say it
plainer), or another host's stop file still holds the id (its watcher's next sweep removes it; `lanex msg status`
there). Nothing held although a `stop` was sent: the lane is not in `stop=`, the line is not in the settings, or
the watcher is dead and no showing gave the stop yet.

## An idle session: `lanex msg wait [<lane>] [--deadline <s>]` and the hook `Stop-wait`

A session that ended its turn calls no hook until something starts a turn. The **waiter** is that something:

- **`lanex msg wait [<lane>] [--deadline <s>]`** (the lane: the argument, else the lane of the command; the
  deadline 7200 s by default) blocks until the lane has an unshown message (any urgency, `later` too), then prints
  one line, `lanex msg: <n> for lane <lane>: lanex msg read`, and exits 0. It **marks nothing**: the woken
  session's own hooks (`UserPromptSubmit` at a wake) show the messages. Exit 4 at the deadline, no line; exit 1 at
  once, `lanex msg: a waiter runs for lane <lane>`, when another waiter holds the lock `inbox/.waiter.<lane>`
  (`flock`, held while it lives: one waiter a lane); exit 0 with no line when its parent process is gone (looked
  at every round: the waiter of a session that ended must not keep the next session's waiter out); exit 3 with
  no box
- **How it looks:** at the flag `inbox/<lane>` twice a second (a file's existence: no `psql`). The flag there, it
  asks the database for the lane's unshown count: more than none is the wake; none, the flag is stale, and it is
  removed (only when older than the question) and waited past, so a stale flag never wakes a session in a loop.
  With the watcher dead or never run (`inbox/.watch` missing or older than 180 s) it asks the database at its
  start and every 30 s. A database that cannot be reached is asked again 30 s later
- **The hook `Stop-wait`** (Task 0's form: `asyncRewake`): a second `Stop` entry in
  `template/msg-hooks-settings.json`, `"asyncRewake": true`, `"timeout": 7300`. The session program runs it in the
  background at every `Stop` (also when `stop_hook_active` is true: the turn a wake started ends with a `Stop` too,
  and needs the next waiter). It is silent and gone at once (exit 0) in a job, for a subagent, with no box, no
  lane, a lane `lanes=` leaves out, or when the lane's waiter lives (the lock decides: every `Stop` starts one).
  Else it runs `wait`'s loop for the lane and, on a message, prints the `wait` line on **stderr** and exits **2**:
  the program then starts a turn with that line. At 7200 s it ends with exit 0 (before the program's own
  `timeout`); a session that is archived takes its waiter with it (Task 0)
- **A waiter of a working session.** The waiter started at a turn's end lives on when the owner starts the next
  turn. A message then is usually shown by that turn's hooks first (the waiter then finds nothing and waits on);
  when the waiter is quicker, the wake comes while the session works, and `lanex msg read` shows nothing new.
  A wasted line, never a lost message
- **The fallback by rule** (no `asyncRewake`): a session that ends its turn to wait first starts `lanex msg wait`
  as a background command; a background command's end wakes the session but shows nothing of its output, so the
  rule says: at its end, `lanex msg read` (Task 6)

By hand:

```sh
lanex msg wait lane-a --deadline 60; echo "exit $?"   # 0 and the line when lane-a has an unshown message, 4 at 60 s
lanex msg send --wait 120 lane-a "is the host free?"   # the id; exit 0 once lane-a's session was shown it
```

What goes wrong: an idle session never wakes: no `Stop-wait` line in the settings (the template's two `Stop`
entries), or the watcher is dead and the message came less than 30 s ago, or a waiter of an ended session still
holds the lock (its parent is gone, so it ends within a second; `ls -l ~/.local/state/lanex/inbox/.waiter.*` and
`fuser` on it show who holds it). A session woken again and again: a flag that keeps coming back with something
unshown behind it that the session's hooks do not show (its lane by `sessions/<id>` differs from the waiter's):
`lanex msg list --unread` from its worktree.

## `lanex-watch`'s lines for the box

The coordinator's watch (`bin/lanex-watch`) reads the box through `lanex-msg list <lane> --unread` and `lanex-msg
status` (on the `PATH`, under `timeout 10`; missing or any exit but 0: no line, the watch as before), every round:

| Line | When | The coordinator |
|---|---|---|
| `MESSAGE coordinator: <n> unread` | its own box holds unshown messages | `lanex msg read` |
| `UNREAD <lane>: <id> <n> min` | the oldest unread message (unshown, or wanting an acknowledgement and not acked) for a lane running or waiting is older than `--unread` s (120; its time is a whole minute, counted from its end: up to 59 s late, never early) | the nudge: one line with no content, by the built-in `SendMessage` to the session's local name, else the session tools' `send_message` |
| `WATCHER <host>: <n> min` | `status` says the host's watcher is dead (180 s) | tell the owner |

The order of a round: `LEFT, WAITING, MESSAGE, UNREAD, PENDING, QUIET, OVER, WATCHER, FULL`. With `--carry`, the
carry file also keeps what was told (`told MESSAGE <n>`, `told UNREAD <lane> <id>`, `told WATCHER`): no `MESSAGE`
for the same or a lower count, no `UNREAD` for the same id, no `WATCHER` while it stands; a higher count, a new
id, or a `WATCHER` that cleared and came back is told again, and a line behind them is printed. `QUIET` is kept the
same way (`told QUIET <lane> <the conversation file's time> <told at>`, since 2026-12-16): told again when the lane
wrote and went quiet again, or after `--quiet-remind` s (7200); a lane whose `quiet_until=` is ahead (`lanex state
<lane> running "<note>" --quiet-until <time>`) has none. `--once` (a host's timer) has `WATCHER` as a standing line
and never `MESSAGE` or `UNREAD`.

## The table

```sql
create table if not exists messages (
  id           bigint generated always as identity primary key,
  sent         timestamptz not null default now(),
  from_lane    text not null,
  from_session text not null default '',
  from_host    text not null,
  to_lane      text not null,
  kind         text not null default 'note' check (kind in ('note','question','answer','task','nudge')),
  urgency      text not null default 'next' check (urgency in ('next','later','stop')),
  body         text not null check (char_length(body) between 1 and 4000),
  reply_to     bigint references messages (id),
  owner_words  text not null default '' check (char_length(owner_words) <= 1000),
  shown        timestamptz, shown_by text, shown_to text,
  reshown      timestamptz,
  acked        timestamptz, ack_note text,
  expires      timestamptz
);
create index if not exists messages_unshown on messages (to_lane) where shown is null;
create index if not exists messages_unacked on messages (to_lane) where shown is not null and acked is null;
-- trigger messages_notify, after insert, for each row: perform pg_notify('lanex_msg', new.to_lane)
create table if not exists msg_schema (version int not null);   -- one row: 2
create table if not exists message_seen (                        -- schema 2: a mark per session
  message_id bigint not null references messages (id),
  session    text   not null check (session <> ''),
  seen       timestamptz not null default now(),
  seen_by    text   not null,               -- the event's name, or 'read'
  primary key (message_id, session)
);
```

- `from_lane`, `to_lane`: a lane's name, or `coordinator`; `owner` only on rows the owner's own way writes (never
  `lanex msg send`, step 6)
- `shown`, `shown_by`, `shown_to`: when a hook or `read` first gave the message to a session, which event, which
  session; `reshown` the second showing of a message still waiting for its acknowledgement; `acked`, `ack_note`
  the session's acknowledgement. They stay the **first** showing: what the sender sees (`send --wait`, `list`'s
  state, `status`'s `unread`, the watcher's flag, the waiter, `lanex-watch`'s `UNREAD`) reads them as before
- `message_seen`: which session was shown which message, when, by which event (`read` or the hook's); written by
  every showing to a session with an id (`on conflict do nothing`: the first stays)
- Rows are kept for good: the box is also the record
- **The way back**, by hand, after the tool's commit is reverted (not needed for the old tool to run, which never
  reads `message_seen`):
  `psql "service=box" -c 'drop table message_seen' -c 'update msg_schema set version = 1'`

## By hand

What `init` does, for a person at a shell (the service file and `.pgpass` in place):

```sh
psql "service=box" -c 'select 1'            # the database answers
lanex msg init                              # the box; prints schema 2
psql "service=box" -c '\d messages'         # the table as above
psql "service=box" -c 'listen lanex_msg'    # a notification arrives at this session's next statement
```

What goes wrong: `lanex msg: no box here` (no `msg.conf` in `$LANEX_HOME`); `... cannot be reached (service box):
...` (the service's host, the network, `pg_hba.conf` or the password: `psql "service=box"` by hand shows the
same line); `... refused ...: permission denied for schema public` (the role may not create tables there);
`lanex msg: the box is at schema 1, this tool needs 2: lanex msg init` from `read` (exit 3; a hook says the same in
`msg.log` and shows nothing, marking nothing): the tool was pulled before the box was taken to schema 2, and
`lanex msg init` does it.
