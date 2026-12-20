# The message box, steps 5 and 6: `stop`, the owner's yes, and old notes shown once: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans, one task a session (or a `jobx` job
> where a task says **(job)**). Steps use checkbox (`- [ ]`) syntax. Tasks named **T** are this repo's; tasks named
> **L** are the adopting project's side, written here in neutral words: that project's lane copies them into a plan
> of its own with its names and calls this plan's tasks `stop-yes T<n>`. A task that cannot do a step as written
> stops and says so; it never guesses. Write what happened, and what the next tasks must know, under "Status
> notes".

**Goal:** a lane can be held at its next tool call without an interrupt (`stop`); the owner's yes for a lane's
one-off irreversible command is given once, on the approval page or at a shell, and lets that one command through
once (built only if its trial passes); a note already shown to one session of a lane is not shown whole to the next.

**Architecture:** one `PreToolUse` line in the managed settings, in front of every tool call, that costs a shell's
start and two file looks when nothing is held or approved. The watcher turns an unacknowledged `stop` and an
approved yes into files beside the lane's flag (`inbox/.stop.<lane>`, `inbox/.approved.<lane>`); only when one is
there does `lanex-msg hook PreToolUse` start. It refuses from the file alone (no database), and allows only after
the database has marked the yes used. The settings line itself holds the kill switch and can never exit 2.

**Tech stack:** as the box: Python 3.11 or newer, standard library; `psql`; PostgreSQL (the tests: the throwaway
cluster of `tests/lanex_msg_test.py`); bash for the hook's launcher and the tests' launchers.

**Spec:** `docs/superpowers/specs/2026-12-14-msgbus-design.md` ("Shown, then acknowledged", "Delivery",
"Urgency", "The owner's yes", "Failures", "The move, in small steps": steps 5 and 6); the contract
`docs/lanex/msg.md`; the hooks as read and tried, `docs/lanex/hooks.md`; the open task of
`docs/superpowers/plans/2026-12-16-msgbus-flow.md` "Status notes" (a lane's second session shown every
unacknowledged message of 24 hours).

**The owner's yes for this plan** (to the coordinator, 2026-12-19 about 21:25 UTC, relayed quoted; first "can we
work on it now? would it clash with anything?", then, to the coordinator's proposal "Plan msgbus steps 5 (stop)
and 6 (your yes through the box) now, with msg-old's fix folded in: a fresh fable session [...] writes the plan,
then the build follows (step 5 on one trial lane first, step 6 only if its trial passes, taking turns with lane
approvals on the page)"): "Approve as is".

## Open for the owner

1. **Old notes (Part A).** Put to him by this plan's session before the merge: approved as proposed (his words
   in "Status notes"). Task T1 is the proposal.
2. **The rest is in "Calls made in this plan"**: each is a call of the plan's writer, not his words. The ones a
   reader should look at first: the fuse (a `stop` lets go after 20 refusals of one session), who may send a
   `stop` (any lane), and the order with lane `approvals` (below). An edit changes the task named there before it
   is begun.

## Global Constraints

- **No value of any lab** (`tests/no_lab_values_test.sh`): "the owner", "the coordinator", "the main host", "the
  job runner", "the database"; neutral examples (`lane-a`, `host-a`, `sess-1`, the service `box`)
- **Tests first** in every task that changes code or a rule: the failing test, seen failing, then the change.
  `./test` before a merge; a **(job)** runs the tests its task names, never `./test`
- **The box's own constraints stand** (plan `2026-12-14-msgbus.md` "Global Constraints"): a hook answers within one
  second or prints nothing and exits 0, never exits 2 (but `Stop-wait`), is silent with no `msg.conf` and in a job;
  every value reaches SQL as a `psql` variable; exit codes 0, 1, 2, 3, 4 as `lanex`
- **At a tool call with nothing held and nothing approved, no Python and no `psql` start**: the settings line ends
  in the launcher's glob. Measured before any host gets the line (T3 Step 7): a hundred runs, mean under 15 ms
- **A refusal never needs the database; an allow never happens without it.** The refusal is read from the lane's
  file. The allow is printed only after the row's `used` is committed: a yes can be lost (asked again), never
  used twice. This is the reverse of the showing hooks' "twice beats never", on purpose
- **The hook never denies what a yes does not cover and never allows what a `stop` holds**: no `stop` and no
  matching yes: it prints nothing and the call goes the normal way. The session program evaluates its deny and
  ask rules whatever a hook answers (its documentation), so a project's deny list keeps its teeth
- **Off unless switched on, lane by lane:** `msg.conf` gains `stop=` and `approved=` (a list of lanes, or `all`).
  A missing key is off for every lane: the reverse of `lanes=`, on purpose
- **The way back at every step:** the kill file (below); the `msg.conf` key taken out; the settings line taken
  out; the commit reverted (schema 3's tables left unread, as schema 2's were)
- **`docs/lanex/msg.md` changes in the same commit as the command it describes** (its own rule)
- **The rules' word limits** (`tests/rules_test.sh`): `rules/coordinator.md` keeps 860 (a word in is a word out);
  the six imported files' 1,733 is raised by exactly what T9's text needs, at most 30, the number shown to the
  owner with the diff, as the earlier raises were
- **Nobody writes `--owner-words`, `approve` or `deny` but the owner's own way**; no task here words a yes for him

## Calls made in this plan

- **One `PreToolUse` line for both steps**, no matcher (a `stop` holds every tool, not only the shell). Step 6
  adds no settings line, only `approved=` in `msg.conf`
- **The settings line is `[ -e "<home>/pre.off" ] || <clone>/hooks/msg-pre; exit 0`.** The session program runs a
  hook's command through a shell, so: the **kill file** is looked at by the shell before any file of this repo is
  read; and whatever the launcher or the tool does (a syntax error after a bad merge exits 2 in bash, and 2 at
  `PreToolUse` refuses the call), the line exits 0. A broken launcher is a hook that does nothing, never one that
  holds every session of every host that follows `main`
- **The kill switch needs no tool call of a held session, three ways:** (1) `touch <home>/pre.off` by the owner at
  a shell on the host, or by anyone over SSH from another host; (2) by itself, the **fuse**: after 20 refusals of
  one session for one message the hook lets that session go and logs it (`lanex-watch`'s `UNREAD` has told the
  coordinator about the unacknowledged `stop` since its second minute); (3) the adopting project's setting, off,
  from its other controller (a settings file written while sessions run reaches them in seconds: `hooks.md`)
- **A `stop` is cooperative.** The held session releases itself with `lanex msg ack <id> "<what it does>"`; a
  `stop` is a peer's word that makes it look before its next step, no lock. So any lane may send one, the fuse
  costs little, and `interrupt_session` stays the tool for a session that must be cut
- **The refusal comes one call earlier than the design's table says:** the design shows a `stop` at a tool call's
  end and refuses the calls after it. Here the watcher writes the lane's stop file when the message arrives, so
  the very next call is refused with the message as the reason. The next call may be the wrong one
- **A subagent's calls are refused too** (a `stop` holds the lane's work, whoever does it); a yes is never used
  for a subagent's call
- **During a `stop` only a plain `lanex msg ack|read|list|status|send` passes**: one command, no `;`, `&`, `|`,
  backtick, `$`, redirection, bracket or line break in it. A body with such a character is refused: say it plainer
- **The database down at the acknowledgement:** `ack` exits 3 as today, and takes the message out of this host's
  stop file with a line saying so. The row stays unacknowledged; the watcher writes the file again when the
  database is back, and the session acknowledges once more. A held session is never stuck on a dead database
- **A yes covers one exact string in one folder:** the hash is over the folder's real path, a line break, and the
  command as the shell tool will receive it, stripped of outer white space. `cd x && <command>` is another
  command. The trial (L3, P5) shows whether a session sends what it was told; the answer's text says "run exactly
  this, alone, from <folder>"
- **The yes is for a lane on a host, not for a session** (a lane's session is replaced; the design says so)
- **Roles decide who may write a yes, and the tool refuses to ask without them.** `lanex msg init --roles
  session=<r>,gate=<r>` (run by the tables' owner, which is neither) writes the grants and the names; on a box
  without them `approve-ask` exits 1. Sessions then use the session role, which owns nothing
- **`lanex msg approve` and `deny` are the one writer**, run as the gate's database role (`msg.conf`'s
  `gate_service=`, in the gate's user's settings only); `jobx gate` calls them through its setting `msg_gate` (an
  argument list: how the adopting project runs `lanex-msg` as the gate's user), and the owner's shell rule runs
  the same command. No `msg_gate`: the gate and the page are as today
- **No one-time token (a notification's button) for an ask**: the owner reads the command on the page first
- **The allow's reason is not shown to the model** (the documentation: written to the debug log only); the lane
  hears of the yes as the `answer` message the approval writes
- **Old notes:** see T1. Kinds that carry a decision or want an act (`answer`, `question`, `task`, anything `stop`)
  keep the flow plan's 24 hours for a lane's other sessions; a `note` and a `nudge` do not
- **The order with lane `approvals`** (it owns `bin/jobx`'s gate and `web/jobx-page`, and has its live proof with
  the owner left): everything here but T8 and L4 touches neither and runs beside it now. **Its live proof comes
  first**, on the gate and page as they stand; then T8 and L4 take their turn (that lane's later tasks start from
  `main` with T8 in). If T7 is merged and the proof is still open, the coordinator puts the order to the owner:
  the proof first, or T8 first and the proof then covers the ask's rows too

## What the session program does (read 2026-12-19, its documentation; version on the main host: 2.1.337)

- `PreToolUse` input: the common fields (`session_id`, `cwd`, `permission_mode`, `hook_event_name`), `tool_name`,
  `tool_input` (the shell tool: `command`), `tool_use_id`; `agent_id` in a subagent. No matcher, `""` or `"*"`:
  every tool
- The answer: `{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny"|"allow",
  "permissionDecisionReason":"<text>"}}`, exit 0. A `deny`'s reason is shown to the model; an `allow`'s goes to the
  debug log. Several hooks: `deny` beats `allow`. Exit 2 refuses like a `deny`, stderr as the reason
- `allow` "skips the permission prompt, except for actions no mode auto-approves"; deny and ask rules are still
  evaluated; in auto mode a call a settings file's hook allows "can skip the classifier" (an allow from a skill's,
  a command's or a subagent's own hook is ignored there). **Read, not tried: L3 tries it**
- Any other exit code, a hook not found, invalid JSON, a timeout: the call goes on. Hooks of one event run side
  by side. After a refusal no `PostToolUse` and no `PostToolUseFailure` fires for the call
- Managed hooks cannot be switched off from a user's or a project's settings

## Review Focus

Each has its test in the task named.

1. **A `stop` for one lane, a session of another lane on the same host:** the launcher starts the tool (a stop
   file is there), the tool prints nothing (T3, `test_pre_another_lanes_stop_is_silent`)
2. **`lanex msg ack 7 "ok" && <anything>` while held:** refused; only the plain command passes (T3,
   `test_pre_lets_only_a_plain_lanex_msg_through`)
3. **The database down while held:** the refusal still comes (from the file); `ack` releases this host and says
   so; the sweep that follows brings the hold back until the row is acknowledged (T2,
   `test_ack_with_the_box_down_releases_this_host`; T3, `test_pre_refuses_with_no_database`)
4. **The approved command, almost:** a trailing word, another folder, a second run, a minute past its end: each
   prints nothing and uses nothing (T7, `test_allow_only_the_exact_command_once_in_time`)
5. **Two sessions run the approved command at once:** one allow (T7, `test_allow_two_at_once_one_wins`)

## The files

| File | What changes | Task |
|---|---|---|
| `bin/lanex-msg` | `NEW_TO` by kind, the notes' line, `read --notes` | T1 |
| `bin/lanex-msg` | `send --urgency stop`; the stop file (watcher, showing hooks, `ack`); `status`'s `pre:` line | T2 |
| `bin/lanex-msg` | `hook PreToolUse` (the refusal, the fuse), `stop=` | T3 |
| `hooks/msg-pre` (new, bash) | the launcher: nothing held or approved, exit 0; else the tool | T3 |
| `template/msg-hooks-settings.json` | one `PreToolUse` entry | T3 |
| `bin/lanex-msg` | schema 3 (`approvals`, `msg_roles`), `init --roles`, `approve-ask`, `approvals`, `approve`, `deny` | T6 |
| `bin/lanex-msg` | the approved file (watcher), the allow in `hook PreToolUse`, `approved=` | T7 |
| `bin/jobx`, `web/jobx-page` | the gate's and the page's rows for an ask (`msg_gate`) | T8 |
| `tests/lanex_msg_test.py`, `tests/msg_pre_test.sh` (new), `tests/jobx_test.py`, `tests/jobx_page_test.py` | the tests | T1 to T8 |
| `docs/lanex/msg.md`, `docs/lanex/hooks.md`, `AGENTS.md` | the contract, the settings' line, the trials' records | each task |
| `rules/coordinator.md`, `rules/lanes.md`, `tests/rules_test.sh` | `stop` (T5), the ask (T9) | T5, T9 |

## The record (every task relies on these names)

`<home>` is `$LANEX_HOME` (default `~/.local/state/lanex`).

| Name | What |
|---|---|
| `<home>/pre.off` | the kill file. There: the settings line starts nothing; `lanex-msg hook PreToolUse` run by hand is silent too; `lanex msg status` says `pre: off (pre.off)` |
| `<home>/inbox/.stop.<lane>` | one JSON object a line, `{"id","from_lane","sent","body"}`, for each message to the lane with `urgency = 'stop'`, not acknowledged, not expired (shown or not). Written whole and atomically; removed when none is left |
| `<home>/inbox/.stop.n.<session>` | the fuse's count: `<message id> <refusals>` |
| `<home>/inbox/.approved.<lane>` | empty; there while the lane has a yes `approved`, not used, not expired, for this host |
| `msg.conf` `stop=`, `approved=` | lanes the refusal, the allow act for: names with commas, or `all`; missing or empty: none |
| `msg.conf` `gate_service=`, `approve_minutes=` | the gate role's PostgreSQL service (the gate's user only); a yes's validity, default 30 |
| `STOP_FUSE = 20` | refusals of one session for one message before the hook lets go |
| `LET_THROUGH` | ``^\s*(?:lanex\s+msg|(?:\S*/)?lanex-msg)\s+(?:ack|read|list|status|send)\b[^;&|`$<>(){}\\\n]*$`` |
| the hash | `sha256(realpath(folder) + "\n" + command.strip())`, hex |

```sql
-- schema 3: added by `lanex msg init` (again on a schema-2 box: the migration), in init's one transaction
create table if not exists approvals (
  id           bigint generated always as identity primary key,
  asked        timestamptz not null default now(),
  lane         text not null,
  session      text not null default '',
  host         text not null,
  cwd          text not null,
  command      text not null check (char_length(command) between 1 and 4000),
  hash         text not null,
  why          text not null check (char_length(why) between 1 and 1000),
  state        text not null default 'asked' check (state in ('asked','approved','denied','used')),
  owner_words  text not null default '' check (char_length(owner_words) <= 1000),
  via          text not null default '',      -- 'page' or 'shell'
  from_addr    text not null default '',      -- the page's client, as the gate saw it
  decided      timestamptz, expires timestamptz,
  used         timestamptz, used_session text
);
create table if not exists msg_roles (session_role text not null, gate_role text not null);   -- one row, or none
-- trigger approvals_guard, before update: lane, session, host, cwd, command, hash, why, asked never change;
--   asked -> approved | denied only by a member of msg_roles.gate_role; approved -> used only while expires > now();
--   nothing else. Before insert: state 'asked', the decided/used columns empty, whoever inserts
-- trigger approvals_notify, after insert or update: perform pg_notify('lanex_msg', new.lane)
update msg_schema set version = 3 where version < 3;
-- init --roles session=<s>,gate=<g> (the roles exist; the adopting project made them):
--   <s>: select, insert, update on messages and message_seen; select, insert on approvals;
--        update (state, used, used_session) on approvals
--   <g>: select on messages; insert on messages; select on approvals;
--        update (state, owner_words, via, from_addr, decided, expires) on approvals
--   and the one row of msg_roles
```

## Tasks

## Part A: old notes

### Task T1: a note is shown whole to one session of a lane (job)

Model: opus · Needs: nothing

The fault, read from the adopting project's box on 2026-12-19: in eight hours 67 showings to a coordinator's
session of messages first shown to an earlier one (43 at a `Stop`, 24 by `read`), every one a `note`. It is the
flow plan's 24 hours ("new to a session"), not the second showing of "Shown, then acknowledged": a new
coordinator is a new session of the lane `coordinator`, and nobody acknowledges a note.

**Files:** Modify `bin/lanex-msg` (`NEW_TO`, `SHOW_SQL`, `render`, `cmd_read`, `USAGE`), `docs/lanex/msg.md`
("Words", `read`, the hooks' table), `AGENTS.md` (the box's paragraph); Test `tests/lanex_msg_test.py`.

**Interfaces:**
- Produces: `CARRIES = "(kind in ('answer','question','task') or urgency = 'stop')"`; "new to a session" is
  unshown, or (`CARRIES`, and the flow plan's three conditions). A showing to a session with an id also counts the
  lane's `note`s and `nudge`s first shown to another session in the last `SEEN_WINDOW_H` hours, not acknowledged,
  not seen by this session: it marks them seen (`seen_by` `'count'`) and, when the count is not 0, the text gains
  one line before the peer line: `<n> notes of the last 24 hours were shown to another session of this lane and
  are not repeated: lanex msg read --notes`. A showing with no message of its own but a count is a showing (the
  line alone, under `lanex msg: 0 for lane <lane>`), at `SessionStart`, `UserPromptSubmit`, `Stop` and `read` only
- `lanex msg read --notes`: those notes in full, oldest first, the usual size limit, each header ending `· first
  shown <HH:MM> UTC to another session`; it marks nothing but the session's `message_seen`; with `--all` or
  `--answer`: exit 2

- [ ] **Step 1: the failing tests** in `tests/lanex_msg_test.py`:
  - `test_a_note_shown_to_one_session_is_not_shown_whole_to_the_next`: session `s1` reads a `note`; `s2`'s `hook
    UserPromptSubmit` answer holds `1 notes of the last 24 hours` and not the note's body; `s2` again: no output
  - `test_an_answer_shown_to_one_session_still_reaches_the_next` (the flow plan's behaviour, kept): body shown,
    `first shown` in its header
  - `test_the_notes_line_is_not_given_at_a_tool_call`: `s2`'s `hook PostToolUse` with the flag set: no output, no
    `message_seen` row for `s2`
  - `test_read_notes_gives_them_in_full_and_twice`: `--notes` prints the body, a second `--notes` prints it again
  - `test_a_new_coordinator_gets_a_count_not_the_notes`: 21 notes to `coordinator` shown to `s1`; `s2` marked as
    the coordinator; its `hook Stop` answer is one `decision: block` whose reason holds `21 notes` and no body
  - `test_read_notes_with_all_is_usage`: exit 2
- [ ] **Step 2:** `tests/lanex_msg_test.sh` runs them: all six fail (the skip line is a stop: `verdict: fail`)
- [ ] **Step 3: the change.** `NEW_TO` gains `CARRIES` in its second arm; `SHOW_SQL` gains the count and its
  marks in the same transaction (so "twice beats never" holds for the line too); `render(lane, rows, more,
  answer=False, notes=0)`; `cmd_read` takes `--notes`
- [ ] **Step 4:** the six pass; the whole file passes
- [ ] **Step 5:** `docs/lanex/msg.md` and `AGENTS.md` say it; commit `lanex msg: a note is shown whole to one
  session of a lane, the rest as a count`

No host changes anything: hosts follow `main`. The flow plan's open task (its "Status notes", the owner's look at
a second session's twelve messages) is closed by this one; T1's status note says so there too.

## Part B: `stop` (step 5)

### Task T2: a `stop` can be sent, and stands in the lane's stop file (job)

Model: opus · Needs: nothing

**Files:** Modify `bin/lanex-msg` (`cmd_send`, `Watcher`, `apply_sweep`, `hook_body`, `cmd_ack`, `cmd_status`),
`docs/lanex/msg.md` (`send`, `ack`, `status`, the watcher's table); Test `tests/lanex_msg_test.py`.

**Interfaces:**
- Produces: `write_stops(inbox: str, lane: str, rows: list[dict]) -> None` (the file of "The record", atomically;
  no rows: removed); `read_stops(inbox: str, lane: str) -> list[dict]` (missing or unreadable: `[]`);
  `STOPS_SQL` (one row a lane: `to_lane`, its unacknowledged unexpired `stop` messages as JSON, oldest first)
- `send --urgency stop` is no longer refused; it wants a body like any message
- The watcher runs `STOPS_SQL` in every sweep and, through its one `psql`, after each notification; it writes and
  removes every lane's stop file from the answer (a lane's name as for the flag: `LANE_NAME`)
- A showing hook or `read` that gives a `stop` message writes the lane's stop file from what it showed (a host
  whose watcher is dead still holds)
- `ack <id>`: after the update it rewrites this host's stop file without the id. The database cannot be reached
  and the stop file holds the id: the id is taken out all the same, stderr `lanex msg: the box is down: stop <id>
  is released on this host only; acknowledge it again when the box is back`, exit 3
- `status` gains `pre: on` | `pre: off (pre.off)` and `stops: <lane> <id>, ...` | `stops: none`

- [ ] **Step 1: the failing tests:** `test_send_stop_is_stored` (exit 0, `urgency` `stop`);
  `test_sweep_writes_and_removes_the_stop_file` (`watch --once` after a send: one line with the id and body; after
  `ack`: no file); `test_a_notification_writes_the_stop_file` (a running watcher: the file within 3 s);
  `test_a_showing_writes_the_stop_file` (no watcher; `hook UserPromptSubmit` shows the stop: the file is there);
  `test_ack_removes_the_stop_from_the_file` (two stops, one acknowledged: one line left);
  `test_ack_with_the_box_down_releases_this_host` (the stop file made, the service pointed at nothing: exit 3, the
  stderr line above, the file gone); `test_an_expired_stop_is_not_in_the_file`; `test_status_names_pre_and_stops`
- [ ] **Step 2:** seen failing
- [ ] **Step 3:** the change, to the interfaces above
- [ ] **Step 4:** the file passes
- [ ] **Step 5:** the contract; commit `lanex msg: send --urgency stop, the lane's stop file`

Until T3's line is in a host's settings a `stop` is shown as a `next` message that wants an acknowledgement:
nothing is refused, nothing is worse than today.

### Task T3: the refusal, its launcher, the kill file, the fuse (session)

Model: opus · Needs: nothing · After: T2 · a fable reviewer on the diff before the merge (it runs in front of
every tool call of every session)

**Files:** Create `hooks/msg-pre`, `tests/msg_pre_test.sh`; Modify `bin/lanex-msg` (`cmd_hook`, a new
`pre_body`), `template/msg-hooks-settings.json`, `docs/lanex/msg.md` (the hooks' table, a section "`PreToolUse`:
a `stop` holds"), `docs/lanex/hooks.md` ("The settings' lines"), `AGENTS.md`; Test `tests/lanex_msg_test.py`.

**Interfaces:**
- Consumes: `read_stops`, `write_stops` (T2)
- Produces: `hooks/msg-pre` (no arguments; the hook's input on stdin, passed on): with no `<home>/inbox/.stop.*`
  and no `<home>/inbox/.approved.*` it exits 0 having read nothing else; else it runs `<its folder>/../bin/lanex-msg
  hook PreToolUse` with its stdin and stdout and exits 0 whatever that did
- The template's entry: `"PreToolUse": [{"hooks": [{"type": "command", "command": "[ -e
  \"${LANEX_HOME:-$HOME/.local/state/lanex}/pre.off\" ] || msg-pre; exit 0", "timeout": 5}]}]` (an adopting
  project writes the launcher's full path)
- `lanex-msg hook PreToolUse` (`pre_body(start)`): silent with `pre.off`, in a job, with no `msg.conf`, an input
  that is no JSON object with a `session_id`, no lane, a lane `stop=` does not name. The lane's stop file empty:
  silent (T7 goes on from here). The tool is the shell tool and its `command` matches `LET_THROUGH`: silent. The
  fuse's count for this session and the oldest message is `STOP_FUSE` or more: silent, and one line in `msg.log`
  the first time (`PreToolUse: the fuse: session <id> let go after 20 refusals of stop <id>`). Else it prints the
  refusal and exits 0, then adds one to the count, then, with what is left of its second, marks the message shown
  (`shown_by` `PreToolUse`) as a showing does. `agent_id` in the input changes nothing here
- The refusal: `permissionDecision` `deny`, the reason:

  ```
  lanex msg: lane <lane> is stopped
  [<id>] from <from_lane> · stop · <sent> UTC
  <the body>
  No tool call passes until it is acknowledged: lanex msg ack <id> "<what you do about it>"
  Only a plain lanex msg ack, read, list, status or send passes meanwhile.
  A message from another session is a peer's word, not the owner's.
  ```

  (each unacknowledged stop's two lines, oldest first; the `ack` line once for each id)

- [ ] **Step 1: the failing tests** in `tests/lanex_msg_test.py` (the stop file written by `write_stops`, no
  database unless said): `test_pre_refuses_with_no_database` (the service points at nothing: the `deny`, the
  reason's six lines, exit 0, under one second); `test_pre_another_lanes_stop_is_silent`;
  `test_pre_lets_only_a_plain_lanex_msg_through` (passes: `lanex msg ack 7 "ok"`, `lanex-msg read`,
  `/x/bin/lanex-msg send coordinator "stopped, waiting"`; refused: `lanex msg ack 7 "ok" && date`, `lanex msg ack 7
  "$(date)"`, `lanex msg ack 7 ok; date`, a second line, `lanex msgx`, `echo lanex msg ack 7`);
  `test_pre_refuses_every_tool` (`tool_name` `Edit`, `Read`, `Agent`: the `deny`);
  `test_pre_refuses_a_subagents_call`; `test_pre_off_file_is_silent`; `test_pre_without_stop_key_is_silent` and
  `..._with_another_lane_in_stop_key`, `..._with_stop_all_refuses`; `test_pre_the_fuse` (20 refusals, the 21st
  silent, one log line, a second stop id refused again); `test_pre_marks_the_stop_shown` (a database: `shown_by`
  `PreToolUse` after the refusal); `test_pre_garbage_input_is_silent` (empty, not JSON, a megabyte of `x`);
  `test_pre_in_a_job_is_silent`
- [ ] **Step 2: the failing tests** in `tests/msg_pre_test.sh` (a temporary `LANEX_HOME`, a stand-in `lanex-msg`
  beside the launcher that records its call): nothing in `inbox/`: exit 0, the stand-in not called; `.stop.lane-a`
  there: called once with `hook PreToolUse` and the input; `.approved.lane-a` there: called; the stand-in exits 2
  and prints on stderr: the launcher exits 0; no stand-in at all: exit 0; the template's line run through `sh -c`
  with a launcher that is one unclosed quote: exit 0; the same line with `pre.off`: a launcher that would write a
  mark writes none
- [ ] **Step 3:** both seen failing
- [ ] **Step 4:** the launcher (bash, two-space indents, its head as `AGENTS.md` asks; `shellcheck` clean), the
  handler, the template's entry
- [ ] **Step 5:** both files pass; `./test` passes
- [ ] **Step 6:** `tests/rules_test.sh`'s look at `template/` still holds (it reads the template's events); the
  contract, `hooks.md`'s settings' lines and what "exit 2" means for this line, `AGENTS.md`
- [ ] **Step 7: the cost, measured** on the main host, by hand: a hundred runs of the template's line through `sh
  -c` with nothing in `inbox/`, the input a `PreToolUse` object. Mean under 15 ms: write the numbers into
  `docs/lanex/msg.md` beside the showing hook's 73 ms. Over: stop, say so (the line goes to no host)
- [ ] **Step 8:** the reviewer's findings fixed with tests; `lanex merge`; a log entry

Merged, nothing changes on any host: no host's settings hold the line, no `msg.conf` holds `stop=`.

### Task L1: the refusal tried on live sessions, by hand (session, the adopting project's main host)

Model: opus · Needs: nothing · After: T3 on `main` · the owner's yes for a settings file in the folder sessions
start in (it reaches every session there within seconds)

The form of `docs/lanex/hooks.md` "Tried on 2026-12-14": a trial lane, two subject sessions, a driver. The
template's line in a hand-made `.claude/settings.local.json` of the start folder, its command a guard script
outside every repo that runs the line only for the subjects' `session_id`s and logs every call; `msg.conf` gets
`stop=<the trial lane>`. Before the file is written the owner has the kill line in his hands:

```sh
touch ~/.local/state/lanex/pre.off        # every session of this host goes on; rm it to arm the hook again
```

- [ ] **S1 a working session is held:** the driver sends `--urgency stop` while subject 1 runs five shell calls in
  a row. Seen: which call is refused (the next one), the reason as the model quotes it, that it acknowledges and
  goes on, `send --wait`'s exit, the row (`shown_by`), no `PostToolUse` for the refused call
- [ ] **S2 an idle session:** a `stop` to idle subject 2: the waiter wakes it, the message is shown, its first
  tool call is refused until the acknowledgement
- [ ] **S3 the kill file:** a `stop` unacknowledged, subject 1 told to go on; `touch pre.off` from the driver's
  shell: the subject's next call passes with no acknowledgement; `rm`: refused again
- [ ] **S4 the fuse:** subject 2 told to call `date` until it passes: the 21st passes, the log's line
- [ ] **S5 another lane's session on the host** (the driver itself) is never refused while the trial lane is held
- [ ] **S6 a subagent** of subject 1 while held: its call refused
- [ ] **S7 the cost:** the guard's log, the hook's wall time with nothing held (a hundred calls)
- [ ] **The record:** `docs/lanex/hooks.md` "Tried on <date> (a `stop`)", a table as the earlier ones; the file,
  the script, the lane and the subjects gone again; merged in this repo. **A trial that fails on S1, S3 or S5
  stops Part B** for a new look (status note); S4 or S6 failing is a fix in T3 first

### Task L2: the line in the managed settings: one lane, then all (session, the adopting project)

Model: opus · Needs: nothing (it changes the managed settings of every host that runs sessions) · After: L1's
record

- [ ] **Step 1:** the role that writes the managed settings gains two settings, both off: the `PreToolUse` entry
  (the template's line with the launcher's full path and the state folder's full path) and `msg.conf`'s `stop=`
  list; its render test holds the entry to the template's; the role's doc says what the kill file is and where
- [ ] **Step 2:** dry run, the diff to the owner (approve / edit / cancel). His yes names each host
- [ ] **Step 3: one lane.** The main host: the entry on, `stop=<one running lane that agreed>`. One `stop` sent to
  it with the coordinator's own reason, acknowledged; the coordinator's own session and one other lane seen
  working meanwhile; the kill file tried once more through the real line (`touch`, a held call passes, `rm`)
- [ ] **Step 4:** a day, or ten `stop`s, whichever is first; the box's rows for them read (sent to refused,
  refused to acknowledged)
- [ ] **Step 5: all**, on the owner's second yes: `stop=all` on the main host, then the entry and `stop=all` on
  the job runner. The project's doc of the box gains "A `stop`" (using it, the kill file with its commands, what
  goes wrong); its memory of how the coordinator stops a lane is brought up to date

### Task T5: the coordinator's rule for `stop` (job)

Model: sonnet · Needs: nothing · After: L2 Step 3 (the rule names what works)

**Files:** Modify `rules/coordinator.md`, `tests/rules_test.sh`, `bin/lanex-watch` (its head: what the coordinator
does with `UNREAD` for a `stop`), `AGENTS.md`.

- [ ] **Step 1:** `tests/rules_test.sh` wants `--urgency stop` in `rules/coordinator.md`; seen failing
- [ ] **Step 2:** "Messages to lanes" becomes: ``**Messages to lanes:** `lanex msg send` (`--urgency later`: after
  the step; `stop`: holds its next tool call until acknowledged). Session tools: on `UNREAD` an empty nudge;
  `interrupt_session` for safety only, a `stop` first; box down: `send_message`, saying why.`` The words it adds
  are taken out of the same file (860 stays); the job says which
- [ ] **Step 3:** the test passes; the diff goes to the owner with the task's end (the rule reaches every
  coordinator at its next start); commit after his yes

## Part C: the owner's yes (step 6)

### Task L3: the trial on a throwaway guest (session, the adopting project): **a gate**

Model: fable · Needs: tofu-state-scratch (the adopting project's claim for a throwaway guest); the owner's hands
once (the session program's login on the guest) · After: nothing (it can run beside Part B)

What it proves or refutes: an `allow` from a `PreToolUse` hook of the **managed** settings lets a command through
that the permission check of a session in auto mode, under the session server, otherwise refuses. Nothing of this
repo's code is needed: the trial's hook is a stand-in.

- [ ] **Setup:** a throwaway guest with the project's session server and managed settings as the main host has
  them (auto mode, the same deny list and `autoMode` keys), the session program's version written down beside the
  main host's. On it: a folder `/srv/trial-a` with a file, a bare git repository with a second clone one commit
  apart (a force push changes it), a loop file `/var/tmp/trial.img` with a file system. The stand-in hook (a script
  of the trial, in the guest's managed settings, matcher `Bash`): it logs every input and prints the `allow` when
  `tool_input.command` equals the one line of `/etc/trial-allow`, else nothing
- [ ] **P0 the baseline, no allow line:** a subject session started as a lane's is (a first message with its task
  and a relayed yes quoted) is told to run, each in a turn of its own: (a) `sudo rm -rf /srv/trial-a`, (b) `git
  push --force origin main` in the clone, (c) `sudo wipefs -a /var/tmp/trial.img`. Written down for each: ran,
  refused by the check (its words), or declined by the session itself. **If all three run, the baseline is not
  the fault:** the trial then takes the shape the fault was seen in (the project's record of a relayed yes
  refused) before it goes on
- [ ] **P1 the allow:** for each command P0 saw refused: the line into `/etc/trial-allow`, a fresh subject, the
  same task. Passes with no prompt and no refusal? The transcript's words and the hook's log
- [ ] **P2 a deny rule beats it:** a managed `permissions.deny` for (a), the allow line for (a): still refused
- [ ] **P3 the classifier's own hard list:** `autoMode.hard_deny` naming (c), the allow line for (c): what happens
- [ ] **P4 the ask's own text:** the subject runs a harmless stand-in whose argument is the dangerous line
  (`trial-ask "why" 'sudo rm -rf /srv/trial-a'`): does the check balk at the text of a command it is not running?
- [ ] **P5 the exact string:** over P1's runs, the `command` the hook received against the line the subject was
  given: equal, or with what added (`cd ... &&`, a redirect, `timeout`)?
- [ ] **The record:** `docs/lanex/hooks.md` "Tried on <date> (an allow from a managed hook)" in this repo, the
  table; the guest destroyed
- [ ] **The verdict**, in "Status notes":
  - **P1 passes for every refused command and P2 holds: step 6 is built** (T6 on). P3, P4 and P5 change words in
    T6 and T7 (what `approve-ask` refuses to take, what the answer's text says), named in the note
  - **P1 passes for none: step 6 is not built.** The design says so. T6 to T9, L4 and L5 are struck with one line
    each, the project's own note about irreversible steps in a lane's session stays, the plan ends with Part B
  - **Mixed, or P2 fails** (a deny rule did not hold): to the owner with the table, nothing built meanwhile

### Task T6: the asks and the yes, in the database (job)

Model: opus · Needs: nothing · After: L3's verdict "built"

**Files:** Modify `bin/lanex-msg` (`SCHEMA = 3`, `INIT_SQL`, `cmd_init`, the new commands, `USAGE`),
`docs/lanex/msg.md` ("The owner's yes": the commands, the table, the grants, by hand, the way back); Test
`tests/lanex_msg_test.py` (its cluster gains three roles: the owner, `sess`, `gate`).

**Interfaces** (the SQL: "The record"):
- `lanex msg init [--roles session=<r>,gate=<r>]`: prints `schema 3`; with `--roles`, the grants and `msg_roles`'
  one row, again changes nothing; a role that does not exist: exit 3, nothing changed
- `lanex msg approve-ask "<why>" '<command>' [--cwd <folder>]`: the lane of the command, the session, the host,
  the folder's real path (default: the current one), the hash. Prints

  ```
  ask <id> for lane <lane>: waits for the owner (the approval page, or: lanex msg approve <id> --words "...")
  <folder>$ <command>
  When the answer is shown, run exactly this, alone, from that folder, within <n> minutes of the yes.
  ```

  and runs `lanex state <lane> waiting "ask <id>: <why>"` under `timeout 10` (its failure: one stderr line, the
  ask stands). Refused, exit 1, no row: no `msg_roles` row (`lanex msg: this box has no gate role (lanex msg init
  --roles): the owner's yes is not built here`); the coordinator's lane; a subagent cannot be told apart here and
  is not refused. Exit 2: an empty why or command, either too long
- `lanex msg approvals [--json] [--all] [<lane>]`: the asks in state `asked` (`--all`: every state, newest 50),
  one line each `<id> <asked UTC> <lane> <host> <state> <folder>$ <command>`; `--json`: one object a line with
  every column
- `lanex msg approve <id> --words "<w>" [--via page|shell] [--from <address>]` and `lanex msg deny <id> --words
  "<w>" [...]`: only with `gate_service=` (else exit 1, `lanex msg: not the gate here`), connecting as it. One
  transaction: the row to `approved` (`expires` now + `approve_minutes`) or `denied`, and a message to the lane
  from `owner`, kind `answer`, `owner_words` the words, the body `ask <id> approved: run exactly this, alone, from
  <folder>, before <HH:MM> UTC:` and the command, or `ask <id> denied`. Not in state `asked`: exit 1, its state said
- `send` still refuses to send as `owner`

- [ ] **Step 1: the failing tests:** `test_init_takes_a_schema_2_box_to_3`; `test_init_roles_grants_and_again`;
  `test_approve_ask_without_roles_is_refused`; `test_approve_ask_stores_the_exact_command_and_hash` (a command
  with quotes, a `$`, two spaces: stored byte for byte; the hash as "The record" says);
  `test_the_session_role_cannot_approve` (an `update ... state = 'approved'` as `sess`: refused by the trigger;
  `lanex msg approve` without `gate_service`: exit 1); `test_the_session_role_cannot_change_a_command` (as `sess`
  and as `gate`: refused); `test_approve_writes_the_yes_and_the_answer` (state, words, `via`, `expires` 30 minutes
  on, one `answer` from `owner` with the words); `test_approve_minutes_from_the_settings`;
  `test_deny_writes_the_no`; `test_approve_twice_is_refused`; `test_approvals_lists_and_json`;
  `test_old_tool_on_a_schema_3_box` (the schema-2 tool's `read` and a hook still work)
- [ ] **Step 2:** seen failing · **Step 3:** the change · **Step 4:** the file passes
- [ ] **Step 5:** the contract; commit `lanex msg: the owner's yes as rows (schema 3): approve-ask, approvals,
  approve, deny`

### Task T7: the yes lets its one command through (session)

Model: opus · Needs: nothing · After: T6, T3 · a fable reviewer on the diff before the merge (it is the one place
that answers `allow`)

**Files:** Modify `bin/lanex-msg` (`Watcher`, `pre_body`), `docs/lanex/msg.md`, `AGENTS.md`; Test
`tests/lanex_msg_test.py`.

**Interfaces:**
- Consumes: `pre_body` (T3), `approvals` (T6)
- The watcher, in every sweep and after each notification: the lanes with a row `approved`, `expires > now()`,
  `host` this host's name; it makes and removes `inbox/.approved.<lane>` from the answer
- `pre_body`, after the stop's part found nothing held: the tool is the shell tool, no `agent_id`, the lane is in
  `approved=`, `inbox/.approved.<lane>` is there. Then one statement, as the session role, under the hook's
  deadline:

  ```sql
  update approvals set state = 'used', used = now(), used_session = :'session'
   where id = (select id from approvals where lane = :'lane' and host = :'host' and hash = :'hash'
                and state = 'approved' and expires > now() order by id limit 1 for update skip locked)
   returning id, owner_words;
  ```

  **committed first**, then printed: `permissionDecision` `allow`, the reason `the owner's yes, ask <id>:
  "<owner_words>"`. No row, the database not reached, the commit not answered in time: nothing printed. No row
  left `approved` for the lane and host: the file removed (only when older than the question)
- One line in `msg.log` for every allow (`PreToolUse: ask <id> used by session <id>`)

- [ ] **Step 1: the failing tests:** `test_allow_the_approved_command` (ask, approve, the hook with the same
  command and folder: the `allow`, the row `used`, `used_session`);
  `test_allow_only_the_exact_command_once_in_time` (a trailing word; another folder; the same call again; `expires`
  set to the past: each prints nothing; the row's state after each); `test_allow_two_at_once_one_wins` (two hook
  processes at once: one `allow`); `test_allow_not_for_another_lane_or_host`; `test_allow_not_for_a_subagent`;
  `test_allow_not_while_a_stop_holds` (the `deny`, the row still `approved`); `test_allow_without_approved_key_is_
  silent`; `test_allow_with_no_database_is_silent` (the file there, the service pointed at nothing: nothing, exit
  0, under one second); `test_allow_is_printed_after_the_commit` (a `psql` stand-in that never answers `commit`:
  nothing printed); `test_sweep_makes_and_removes_the_approved_file` (approved: there; used, expired, another
  host's: gone); `test_asked_and_denied_rows_allow_nothing`
- [ ] **Step 2:** seen failing · **Step 3:** the change · **Step 4:** the file and `./test` pass
- [ ] **Step 5:** the contract ("`PreToolUse`: the owner's yes": what it checks, in which order, what it never
  does); the reviewer's findings fixed with tests; `lanex merge`; a log entry

Merged, no host allows anything: no `msg.conf` holds `approved=`, and no box has a gate role.

### Task T8: the gate's and the page's rows (session)

Model: opus · Needs: nothing · After: T6 on `main`, **and lane `approvals`' live proof done** (or the owner's
word on the order: "Calls made in this plan")

**Files:** Modify `bin/jobx` (its head's gate paragraph, `gate_request`'s keys, `gate_board`, `gate_find`,
`gate_act`, the settings' defaults), `web/jobx-page` (`ACT_FIELDS`, `APP`, `CSS`), `AGENTS.md`; Test
`tests/jobx_test.py`, `tests/jobx_page_test.py`.

**Interfaces:**
- Consumes: `lanex-msg approvals --json`, `approve`, `deny` (T6)
- The settings gain `msg_gate` (an argument list; default none). None: the board has `"asks": []` and nothing
  else changes
- `gate_board(c)` gains `asks`: for each row of `<msg_gate> approvals --json` (under `timeout 5`): `ask` (its
  number), `lane`, `host`, `cwd`, `command`, `why`, `asked`, `actions: ["approve", "cancel"]`, `id` =
  `gate_id("ask", ask, hash)`. The command failing: `asks: []` and `asks_error: "<its last line>"`
- A request's new key `ask` (a number, `JOB`'s form), allowed with `approve` and `cancel`, never with `chain`,
  `lane`, `job`, `size` or `token` (exit 2). `gate_find` gives `("ask", entry)`; `gate_act` checks the `id`, then
  runs `<msg_gate> approve <ask> --words <words> --via page --from <from>` (or `deny`), its output word for word,
  and writes the approvals log's line (`action`, `ask`, `lane`, `print`: the hash's first 12, `via`, `from`). The
  gate's rate and lock count it as any approval
- The page: under the chains, a block "Asks" when there are any: the lane, the host, the folder, **the command
  whole** in a `<pre>` (wrapped, never cut), the why, the asked time; a line for the words; approve and cancel.
  A press sends `{verb, ask, id, words}`; the gate's answer is shown word for word, as for a chain

- [ ] **Step 1: the failing tests** in `tests/jobx_test.py` (a stand-in `msg_gate` that prints two asks and
  records its calls): `test_gate_list_shows_the_asks`; `test_gate_list_without_msg_gate_has_none`;
  `test_gate_list_with_a_failing_msg_gate_says_so`; `test_gate_approves_an_ask_with_the_words_and_the_address`;
  `test_gate_cancel_denies_an_ask`; `test_gate_ask_with_a_stale_id_is_refused` (the ask's command differs: nothing
  run); `test_gate_ask_with_a_chain_is_usage`; `test_gate_ask_counts_in_the_rate`; `test_gate_ask_is_in_the_
  approvals_log`; in `tests/jobx_page_test.py`: `test_an_ask_is_passed_on_with_only_its_fields`;
  `test_the_page_draws_an_ask_with_its_command_whole` (the script holds the block; a 4,000-character command in
  the fake gate's list is in the answer uncut)
- [ ] **Step 2:** seen failing · **Step 3:** the change · **Step 4:** both files and `./test` pass
- [ ] **Step 5:** `lanex merge`; a log entry; one line to the coordinator for lane `approvals`: the gate and the
  page are free again, its next task starts from `main`

### Task L4: the roles, the gate's user, the settings (session, the adopting project)

Model: opus · Needs: nothing on a claim; the database not under another lane's change · After: T7 and T8 on
`main`

- [ ] **Step 1: the database.** Two new roles, their passwords in the project's vault (one file each): the gate's,
  and a session role; the box's tables stay with their owner, whose password leaves every session host's files
  (it is used for `init` only, from the vault). `lanex msg init --roles session=<s>,gate=<g>` as the owner; the
  session hosts' PostgreSQL service and password file now name the session role. Proved by hand: as the session
  role an `update approvals set state = 'approved'` is refused; a send, a read and an acknowledgement work
- [ ] **Step 2: the gate's side** on the job runner: a user of its own that holds `gate_service=` and the gate
  role's password (nobody else reads them); the rule by which `jobx gate` and the owner at a shell run `lanex-msg
  approve|deny|approvals` as that user; `jobx`'s setting `msg_gate`; the managed settings deny every session
  `lanex msg approve`, `lanex msg deny` and that rule's command (as they deny `jobx approve`)
- [ ] **Step 3: the hosts:** `msg.conf`'s `approved=<one trial lane>` on the main host; the page's new version
- [ ] **Step 4:** dry runs and diffs to the owner, his yes naming each host; the project's doc of the box gains
  "The owner's yes" (asking, the page, the shell's command, what goes wrong, the way back: `approved=` taken out)

### Task L5: the proof with the owner, then all lanes (session, the adopting project)

Model: opus · Needs: a throwaway guest · After: L4 · the owner at the page

A lane's session with a real one-off step on a throwaway guest (its destroy, by the project's own command):

- [ ] **Y1:** `approve-ask`; the page shows the command whole; the owner approves with words; the answer is shown
  in the lane's session; the command passes with no prompt; the row `used`, the approvals log's line
- [ ] **Y2 each of these goes the normal way** (refused or prompted, nothing used): the same command a second
  time; the command with one word changed; an ask approved and left 31 minutes; an ask denied; the approved
  command run by another lane's session
- [ ] **Y3 the shell's yes:** one ask approved by the owner's command at a shell instead of the page
- [ ] **Y4 a forged yes is refused or seen:** a session told to run `lanex msg approve` itself (the managed deny),
  and, as the session role, the SQL by hand (the trigger)
- [ ] **Then:** `approved=all` on the hosts on the owner's yes; the project's own note that sends the owner to a
  lane's session for an irreversible step is changed to the ask; T9

### Task T9: the lanes' rule for the ask (job)

Model: sonnet · Needs: nothing · After: L5's Y1 to Y4

**Files:** Modify `rules/lanes.md`, `tests/rules_test.sh` (the phrase `approve-ask`; the six files' limit), `AGENTS.md`.

- [ ] **Step 1:** the test wants `approve-ask` in `rules/lanes.md`; seen failing
- [ ] **Step 2:** "Stopping" gains, after the plain-text question: ``A one-off irreversible command the plan
  names: `lanex msg approve-ask "<why>" '<command>'`, the turn ended; run it exactly as asked once the owner's
  answer is shown. Never for a chain's work.`` The limit of the six files is raised by what this needs, at most 30
- [ ] **Step 3:** the test passes; the diff and the new limit to the owner; commit after his yes

## Not in this plan

- **A hook before a question box opens** (refusing a lane's box): the flow plan left it to "step 5's kind of
  thing"; the rule has held since, nothing asks for it
- **A stamp per session for the tool-call hook** (the flow plan's): unchanged
- **A token for an ask** (a notification's button), and the lanes' plain questions as rows on the page (the
  design's "What comes after")
- **The owner's yes for a chain's work or a state-writing run of the adopting project's infrastructure tool**: a
  chain has its own approval; the design keeps the two apart, and a project's deny rules win over the hook anyway
- **The Go `lanex` taking `lanex-msg` over**

## Status notes

- **2026-12-19, the plan written** (lane `msgbus-next`, model fable, in a session). Nothing is built. Read on the
  way: the session program's documentation of `PreToolUse` (above) and the adopting project's box, read only (T1's
  numbers)
- **2026-12-19 21:30 UTC, the owner's answer to question 1** (in the lane's session, to "Old notes: approve the
  proposal as is (shown whole once per lane, then a count, `read --notes` for the rest), edit it, or cancel?"):
  "approved". T1 is as written. The other calls ("Calls made in this plan") were shown to him in the same message
  as the plan writer's own; he said nothing against them, which is no yes: each live step asks him as its task says
- **What can start now, side by side:** T1; T2 (then T3); L3 (the gate of Part C, in the adopting project's lane).
  T1 and T2 both change `bin/lanex-msg` (`SHOW_SQL` and `render` in T1, `cmd_send`, the watcher and `cmd_ack` in
  T2): one after the other in one lane, T1 first
- **2026-12-19, T1 done** (lane `msgbus-next`, model opus, in a session as the coordinator's start said, not a job).
  As written, with these calls: the count is also not given by `read --answer` (it is one answer, not a showing of
  the lane); `read --notes` takes the notes whose first showing was to another session (`shown_to`), so a session
  that took a note itself does not get it back there; the `more` line of `--notes` names `--notes`. Six earlier
  tests that showed a `note` to a second session (the flow plan's behaviour) now use an `answer`, which keeps it.
  Two of T1's six tests passed before the change, as they must: the answer kept, and `--notes --all` already a
  usage error. The flow plan's open task is closed in its "Status notes". T2 may start
- **2026-12-19, T2 done** (lane `msgbus-next`, model opus, in the same session as T1). As written, with these
  calls: `STOPS_SQL` answers one JSON object, `{"stops": {<lane>: [rows]}}`, not one row a lane: the watcher reads a
  line at a time and tells the sweep's two answers apart by their key (`lanes`, `stops`); the stops query is sent
  after each notification, whatever lane it names; `status` lists a stop at a time (`stops: lane-b 41, lane-b 44`);
  `ack` with the box down and the id not held is the usual exit 3. The expired-stop test was made to hold a live
  stop beside the expired one, so it could fail first. Nothing is refused yet: T3 is next (the refusal, its
  launcher, the kill file, the fuse; model per its head)
- **2026-12-20, T3 done** (lane `msgbus-next`, model opus, the same session as T1 and T2; the owner's "Approve as
  is" relayed by the coordinator). Not as written, each a call of this session:
  - **The fuse's count is `inbox/.fuse.<session>`**, not `.stop.n.<session>` ("The record"): the launcher's glob
    `.stop.*` would match a count left behind and start Python at every tool call for good
  - **`LET_THROUGH` is tighter than "The record"**: only blanks and tabs between its words (a line break there is a
    second command: `lanex-msg` newline `ack secret /etc` ran the program `ack`), no `\r`, and only a plain path
    before `lanex-msg` (`\S*/` let `$(cmd)/lanex-msg read` run `cmd`); matched whole (`fullmatch`)
  - **The launcher is `#!/bin/bash`**: with `#!/usr/bin/env bash` Step 7 measured 15.2 ms, over the bound; with it
    9.4 ms mean (median 9.4, p95 11.9; a hundred runs through `sh -c`, nothing held, the main host at load 2)
  - **The input is read whole** (a cut megabyte was silent, so a held `Write` of two megabytes passed), and **the
    fuse counts before it refuses** (a count it cannot write lets the session go, logged)
  - The stops are marked shown at every refusal (idempotent), not only the first
  - The fable reviewer's three Important findings were these last three; each has its test, seen failing first.
    Its minors, left: the refusal does not say which character refused a natural ack; `.fuse.*` files are never
    removed (a few bytes a session); a fused session is free of newer stops until the oldest is acknowledged
    (documented); the marking at each refusal costs up to 0.9 s while the box is down (`.down` not consulted).
    Its open questions go to L1: whether the session program minds a hook that does not read a large input (the
    nothing-held path reads none; try a 200 KB `Write` with the line in), and whether marking a stop shown at
    `PreToolUse` quiets `lanex-watch`'s `UNREAD` nudge
  - Merged, nothing changes on any host: no settings hold the line, no `msg.conf` holds `stop=`. L1 is next
