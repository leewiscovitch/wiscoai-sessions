# The coordinator's stalls: places, a restart nobody saw, quiet lanes, fewer prompts (design)

2026-12-09, lane `coord-fix` (model fable), opened by the coordinator on the owner's yes ("Approve as is"). Design
and plan only: no host and no file of the adopting lab was changed. The plan is
`docs/superpowers/plans/2026-12-09-coord-fix.md`.

This repo holds no value of any lab, so the lab's machines are named by their part: **the main host** (where the
coordinator and most lanes run), **the session server** (the session program's remote-control server, one process
every session of a host hangs under), **its unit** (the service that keeps it running), **the lab's repo** and its
role for the session program.

## What happened

Checked on the main host on 2026-12-09, each from its own source:

1. **Four sessions waited eight hours for a place.** The coordinator made them with `create_session` between
   05:55 and 06:07 UTC; they stayed pending and never attached. The server ran with `--capacity 8`. A session
   that has finished but is not archived keeps its process, and so its place: with eight taken, a new one waits
   and nothing says so. After the coordinator archived old sessions, the four (made again) attached within a
   minute. The session program's documentation does not say what happens at capacity, nor when a place is freed
   (remote-control page); this is what was seen.
2. **The session server was restarted by a package upgrade.** The daily unattended upgrade ran at 06:56; it
   upgraded the C library at 06:57:16 to 06:57:23, and at 06:57:24 the journal shows the unit stopping, with
   the time service, cron and the SSH server in the same second: the restart-after-upgrade tool (needrestart)
   going through every service that held the old library. The server's process started at 06:57:32. Sessions
   came back but slept until spoken to: one lane acted on a relayed answer seven hours later. The background
   watch of the coordinator died with the restart (it is a child of the coordinator's session), so nothing woke
   the coordinator either.
3. **Nothing told anyone.** `bin/lanex-watch` reports a lane's state changes on the board. A session that never
   attached changes no state; a lane whose session sleeps still reads `running`.
4. **Every start, message and archive asks the owner.** `create_session`, `send_message` and `archive_session`
   show an approval with "Allow once" only. A settings file made by hand in the main host's working folder,
   allowing those tools, changed nothing. The server gives each session its own `--allowedTools` list: the
   connector's reading tools, none of those three.

## Goals

- A session that does not attach, a lane that goes quiet, places running out and a restarted server are each
  said within minutes: to the coordinator when it is awake, to the owner's phone when it is not
- A package upgrade never restarts the session server
- The coordinator's routine does not fill the places, and costs the owner as few approvals as the tools allow
- Nothing here needs the Go `lanex`: it works with today's script, and moves into `lanex watch` at the switch

## Not goals

- Removing the approvals (part D: they cannot be removed from our side)
- Waking a sleeping session from a script: no documented way exists; the owner or the coordinator sends it a
  message
- The lab's alerting itself: the lab side only feeds lines to what it already has

## A. The host: the unit is never restarted by an upgrade, twelve places

In the lab's repo, in its role for the session program (plan Task 4):

- **A needrestart rule**, one file in `/etc/needrestart/conf.d/` on every host that runs the unit:
  `$nrconf{override_rc}{qr(^<unit>\.service$)} = 0;` (the unit's name from the role's variable). `0` means
  "never restart this one": needrestart still lists it as running on old libraries, and leaves it. The sessions
  are inside the unit's control group, so the one rule covers them
- **`--capacity 12`**, as a variable of the role. The program's default is 32; 12 is the owner's number. The main
  host has 8 GB and four cores; a session's process was about 0.3 GB on the day, so twelve fit with room for
  what they run. More than that is a question of the VM's size, not asked here
- **The unit's new line takes effect at a restart**, and a restart cuts every session: it stays the owner's
  moment (plan Task 6), by hand from outside the unit, with every lane stopped first. The needrestart rule works
  from the moment it is written

**A window for the unattended upgrade: no.** With the rule in place an upgrade no longer touches the sessions;
what else it restarts (cron, the time service, the SSH server, whose open connections survive) harms no lane. A
window would only move the hour. What stays true: after a library upgrade the server runs on the old library
until its next restart, and a new kernel waits for a reboot (one was waiting on the day). Both are folded into
the owner's restart moment: `sudo needrestart -b -r l` lists what waits (it restarts nothing with `-r l`).

**The hand-made settings file is removed** (plan Task 4), not folded into the role. It did nothing: the
approvals of the three tools are not governed by allow rules (part D), and a session started by the server seems
not to read the folder's settings at all (its environment carries `CLAUDE_CODE_STARTER_READS_FOLDER_SETTINGS=0`:
not documented, so a reading, not a fact; the server's own `--settings <file>` is the documented place for
settings of its sessions). Its two shell rules are not needed under the `auto` permission mode. If a
rule is ever needed for the server's sessions, it goes into a file the role writes and the unit names with
`--settings`, read once at the server's start.

## B. The watcher: three new lines, and a second run that needs no session

### How it reads sessions

`lanex-watch` is a shell script and stays one. It does not call the session tools (they live in the
coordinator's session, behind the owner's account). It reads **what a session leaves on its host**, which is
enough to raise a flag; the coordinator then looks with its own tools (`get_session`, `list_events`) before it
acts. What it reads, each seen on the main host on 2026-12-09 with the session program at 2.1.337:

| What | Where | Used for |
|---|---|---|
| A lane's state, note, `since=`, `worktree=` | `lanex show <lane>` | all three lines |
| A session's conversation file: its change time, and the folders its lines name (`"cwd":"..."`, each line with its `"timestamp"`) | `~/.claude/projects/<folder>/<id>.jsonl` (documented as the hooks' `transcript_path`; it may lag a little) | which lane a session works in, and when it last did anything |
| The server's process and its sessions' processes | `/proc/<pid>/cmdline`: the server is `... remote-control ... --capacity <N>`, a session has `--sdk-url` and `--session-id` | how many places are taken, of how many; when the server started |

Not used: the per-process status files the program keeps (`~/.claude/sessions/<pid>.json`, with `busy`, `idle`
and the session's id). They would say "asleep" within a minute, but nothing documents them, and "idle while the
lane is `running`" is also what a lane waiting on its own background job looks like. Named here for the Go
`lanex`, whose hooks give the same fact properly.

**Which file is a lane's** (changed 2026-12-09, after a false `QUIET`): the newest file with a line, written since
the lane's `since=`, that names the worktree or a folder under it. Not the last line: a session's lines name the
folder its shell stands in, which is the main checkout while `lanex merge` runs, and the watcher then took an
earlier session's file for the same worktree (218 minutes for a lane 30 minutes old). And never a file older than
`since=`: no such file, and `since=` stands in, so `QUIET` is never older than the lane's own state.

Seams for the tests: `LANEX_WATCH_TRANSCRIPTS` (the folder searched, default `$HOME/.claude/projects`),
`LANEX_WATCH_PROC` (default `/proc`).

### The lines

Beside `LEFT`, `WAITING` and `DEADLINE`:

- **`PENDING <lane>: <minutes> min`**: a lane in state `open` whose note begins `starting` and whose `since=` is
  older than `--pending` seconds (default 180). The coordinator writes `lanex state <lane> open "starting"`
  **before** `create_session` (before, so it can never overwrite the session's own `running`); the session's
  first act, `lanex state <lane> running`, ends it. So "not attached" needs no session id and no bookkeeping: it
  is a lane that was started and did not come to life
- **`QUIET <lane>: <minutes> min`**: a lane `running` whose session's conversation file has not changed for
  `--quiet` seconds (default 1800). The file is the newest one whose last line names the lane's worktree or a
  folder under it; none found: the lane's `since=` stands in. A flag, not a verdict: a session inside one long
  call is quiet too, so the coordinator looks first
- **`FULL: <n> of <N> places`**: the sessions' processes are within `--spare` (default 2) of the server's
  `--capacity`. Reported when it becomes true during a run, not when it already was at the start (as with a lane
  already waiting)

A handled line must change the board, or the restarted watch would print it again at once: after `PENDING` the
coordinator either starts again (`open "starting"` anew, which resets `since=`) or writes another note (`open
"no place: told the owner"`); after `QUIET` the lane's session answers (its file changes) or the lane is set
`waiting` with the reason.

### The second run: `--once`, for a timer

The coordinator's watch is a child of the coordinator: when the coordinator sleeps, or the server restarts,
nobody is woken. So the same script runs a second way, from a timer of the host, outside the unit:

- **`lanex-watch --once --state <file>`** makes one round and prints every line that stands now and was not in
  `<file>` at the last round, then `CLEAR <the line's first two words>` for each that stood and is gone, and
  writes `<file>`. Exit 0. It adds **`RESTARTED: the session server started <time>`** when the server's start
  time differs from the one in `<file>` (the first round only records it)
- **Its thresholds are the later ones** (the timer passes `--pending 600 --quiet 2700`): the phone hears only of
  what the coordinator did not deal with in ten minutes, or of a quiet lane it left for 45
- **The lab's side** (plan Task 5, in the lab's repo): a timer every five minutes **in the owner's waking hours
  only** (the calendar line of the timer, in the lab's time zone; outside them it does not run, and the first
  round of the morning reports what stands), and a few lines of glue that hand each printed line to the lab's
  alert sender as a quiet alert, firing on a line and clearing on its `CLEAR`, keyed by the line's first two
  words. The lab's alerting already drops duplicates and limits the rate
- **`RESTARTED` on the phone** tells the owner the one thing only he can start: "the sessions sleep until spoken
  to: ask the coordinator for the state". The coordinator, once awake, sends each `running` lane one message

While the owner is awake and the coordinator works, the coordinator's own push (its notification tool, one per
question, as its rules say) stays the first line; the timer is the second.

### Where it goes at the switch

The Go `lanex` already plans `lanex watch` (its plan's Task 9, Step 3a), a lane `lost` when its session is gone,
and "never started" two minutes after a start. The three lines move into `lanex watch` with the same words;
`PENDING` then reads the board's own `starting`, `QUIET` the hooks' last report. The plan's Task 3 adds that to
Step 3a's text.

## C. The coordinator's rules

In `rules/coordinator.md` (plan Task 3, the text is in the plan):

- **Attached, or said.** `lanex state <lane> open "starting"`, then `create_session`; within two minutes
  `get_session` shows a first turn. Still pending means the places are full: say so, archive a finished session,
  never wait in silence. The watch's `PENDING` is the net under this
- **A finished session is archived when its lane stops or closes**, not kept for a sweep: a kept one holds a
  place. The one exception is the owner being away: a call that asks him holds the coordinator's turn until he
  answers, so then the archives wait for his next message and go in one batch
- **The watch's new lines** and what each asks of the coordinator

The file is at 719 of 720 words. These rules do not fit; the limit goes to **860** (the text in the plan counts
842), in `tests/rules_test.sh` and `AGENTS.md`. The six imported files, the ones every session pays for, are not
touched.

## D. Fewer prompts

### Can the three tools be approved in advance? No

The documentation names exactly two cases in which a connector's tool asks on every call, in every permission
mode, with no "always" offered, and in which allow rules are ignored. The symptoms match both; from inside a
session we cannot see which one applies:

- **The organisation's connector setting `ask`.** "Connector tools your organization set to `ask`" are among the
  "actions no mode auto-approves" (https://code.claude.com/docs/en/permission-modes); the tool then "prompts on
  every call … even in `acceptEdits`, `auto`, and `bypassPermissions`", "matching allow rules don't skip the
  prompt" (https://code.claude.com/docs/en/mcp)
- **The tool's own mark** (`requiresUserInteraction`, set by the connector's server): the prompt shows "on every
  call … and doesn't offer a 'don't ask again' option", and under remote control the program "withholds the
  one-tap action and shows the tool's full permission prompt instead" (same page)

What follows:

- **No settings file of ours changes it**: not the folder's, not the user's, not the managed one, not the
  server's `--settings`. Allow rules for a connector's tools are written `mcp__<server>__<tool>` or
  `mcp__<server>__*` (https://code.claude.com/docs/en/permissions) and work for tools that are not in one of the
  two cases: that is why the reading tools in the server's `--allowedTools` list never ask
- **One look by the owner** (plan Task 6): in claude.ai's settings, under the connectors, whether this
  connector's tools are listed with a choice per tool. If they are and stand at "ask", that is the first case
  and his to change. If the connector is not listed, or offers no choice, it is the second case and stays
- The documentation does not say why an "always" is missing for a given tool beyond these two cases, and says
  nothing about tools that start or archive sessions in particular. If the look finds neither, the question goes
  to the program's makers, not into more settings

### So: fewer calls

- **A lane's next task goes to its idle session**: one `send_message` in place of an archive and a
  `create_session` (one approval, not two), and the session is warm. Only when the model is the same (one model
  per session) and the session has done fewer than three tasks (fresh sessions over long ones); the message
  carries the task, `Model:`, `Needs:` and the owner's yes, and the coordinator writes `open "starting"` first,
  as for a new one. A lane whose next task cannot start now is not kept warm: its session is archived (C)
- **Archives in one batch when the owner was away**, at his next message, while he is at the screen (C)
- **`interrupt_session` only before a relayed answer**, as today; reading tools cost nothing

## What is decided here

| Question | Decision |
|---|---|
| How the watcher reads sessions | Local traces only (the board, conversation files, the process list); the coordinator confirms with its tools |
| How the phone is reached | Awake and working: the coordinator's own notification. Otherwise: a host timer in waking hours, through the lab's alerting |
| A window for unattended upgrades | No; the needrestart rule removes the harm, the owner's restart moment takes up what waits |
| The hand-made settings file | Removed; the server's `--settings` file by the role if a rule is ever needed |
| The coordinator file's word limit | 720 to 860 |
| Pre-approving the three tools | Not possible from settings (cited above); one look by the owner in claude.ai |
