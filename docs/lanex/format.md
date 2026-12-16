# `lanex`: the board's format

Part of the contract (with `commands.md` and `hooks.md`): what is stored where, and how it is written. An
implementation of `lanex` reads and writes exactly this; a human reads and mends it with git and an editor. A
change to a file or key of the board changes this document in the same commit. The why is in the design
(`docs/superpowers/specs/2026-12-07-lanex-tool-design.md`).

## The rules for every file

- The board is a git repo with one branch, `main`. Files are UTF-8 text, lines end in a newline
- A **record** is a file of `key=value` lines: the key up to the first `=`, the value everything after it, as it
  is (no quoting, no escaping; a value may hold `=`, quotes, `$`). One key per line, each key once. A value never
  holds a newline: every newline, carriage return and tab in a text is turned into one space on the way in
- A key with an empty value is left out of the file; a missing key reads as empty. Keys are written in the order
  given below; a key this document does not name is kept and written after the known ones (a newer `lanex` may
  have put it there)
- **Names** (lanes, things, pools, remotes, repos, hosts as written by `lanex`) match `^[a-z0-9][a-z0-9-]*$`. A
  host's name is `$LANEX_HOST`, else the machine's short host name in lower case
- **Times** are UTC, RFC 3339, to the second: `2026-12-07T21:32:26Z`. The clock is `$LANEX_NOW` when set
- **Amounts** are US dollars at list price with two decimals: `3.20`

## The files

```
format                  the format's version
primary                 the name of the remote that takes writes
things                  the things and their pools
limits                  the dispatcher's limits
claims/<thing>          who holds a thing
lanes/<lane>            a lane
reservations/<id>       a thing kept for a lane or the owner for a window
closed/<date>-<lane>    a closed lane's last record
coordinator             the session lanes and jobs report to
coordinators/<since>-<n> the earlier coordinators
```

An empty folder does not exist in git; a missing folder reads as empty.

### `format`

One line: `1`. A `lanex` that finds a higher number than it knows reads nothing and exits 3, naming both
numbers. Written by `setup` (a new board) and `migrate`.

### `primary`

One line: a remote's name, as in `$LANEX_HOME/remotes`. Written by `setup --primary` on a new board and by
`primary`.

### `things`

One line per thing: `<thing> [<pool>...]`, separated by spaces, in the order they were added (the order `list`
prints and `claim --any` tries). No comments, no empty lines. A thing named `owner` in the pool `owner` is the
owner himself. Written by `thing add`, `thing rm`, `migrate`.

### `limits`

A record. Written by `limit`; read by `next`, `tick` and the reasons.

| Key | Value | Missing means |
|---|---|---|
| `slots.<host>` | how many sessions the host may run at once | no limit |
| `tick.<host>` | `on` or `off`: may `tick` start lanes on this host | `off` |
| `day_budget` | the sum of `spent=` of today's lanes (UTC day) above which nothing is `ready` | no limit |
| `lane_budget` | a lane's `budget=` when it has none | no limit |
| `lanes_per_repo` | how many lanes of one repo may run at once | no limit |
| `reserve_guard` | a duration (`30m`, `2h`): how long before a reservation starts the dispatcher gives the thing to nobody else | `0` |
| `order` | `age` or `cheapest` | `age` |

### `claims/<thing>`

A record; the file exists exactly while the thing is held. A claim's condition is "the file does not exist". No
command but `release`, `return`, `finish`, `pass` and `lend` removes or rewrites it; nothing ever does so by a
timer.

| Key | Value | Written by |
|---|---|---|
| `lane` | the lane that holds it (`owner` for the owner) | `claim`, `start`; `lend`, `pass`, `return` change it |
| `for` | a text: what for | `claim --for` |
| `since` | when this holder got it | `claim`, `start`, `lend`, `pass`, `return` |
| `host` | the host the claim was made from | the same |
| `lender` | the lane it goes back to | `lend`; removed by `return` |
| `until` | when the lender expects it back | `lend --until`; removed by `return` |

### `lanes/<lane>`

A record. The lane's branch is its name; its worktree on a host is `<the repo's path there>-<lane>`: neither is
stored.

| Key | Value | Written by |
|---|---|---|
| `repo` | the repo's name (not a path; `$LANEX_HOME/repos` maps it on each host) | `open`, `queue`, `plan` |
| `task` | a text | `open`, `queue`, `plan`, `finish` (the plan's next task) |
| `model` | a text (`opus`) | the same |
| `needs` | a text: `nothing`, things by name, `any <pool>`, joined by `, ` | the same |
| `state` | `queued`, `running`, `waiting`, `idle`, `paused`, `stopped`, `lost`, `done` | below |
| `note` | a text | `state`, hooks, `lend`, the beat, `finish` |
| `since` | when `state` or `note` last changed | every write that changes either |
| `plan` | the plan's file, as a path in the repo | `plan` |
| `task_id` | the plan's task number | `plan`, `finish` |
| `after` | what it waits for, joined by `,`: lanes by name, plan tasks as `<plan's slug>#<n>` | `queue --after`, `plan`, `finish` |
| `hold` | `1` while held | `queue`, `plan`, `hold`; removed by `unhold` |
| `priority` | a whole number, higher first | `queue --priority` |
| `budget` | an amount | `queue --budget`, `plan` |
| `spent` | an amount | `spent`, the turn-end hook |
| `array` | the array it is a part of | `queue --each` |
| `where` | the one host that may start it | `queue --where` |
| `session` | the session's id | the hooks' `start` |
| `host` | the host that has its worktree | `open`, `start` |
| `boot` | that host's boot id when the session was seen | the hooks' `start` |
| `pid` | the session's process there | the hooks' `start` |
| `started` | when `start` made its first commit | `start`; removed by the hooks' `start` |
| `pushed` | the commit of `origin/<lane>` as last pushed by `lanex` | `state stopped`, `finish --stop` |
| `question` | the open question's text | the hooks' `ask`, `ask`, the turn-end hook at the budget |
| `asked` | when it was asked | the same |
| `quiet_until` | until when `bin/lanex-watch` says no `QUIET` for the lane (a long run with no tool call) | `state running --quiet-until`; removed by every other `state` write and by any write that leaves `running` |

**Who sets which state:**

| State | Set by |
|---|---|
| `queued` | `queue`, `plan`, `open`; `finish` when the lane has a next task; `return` to a lender with no session; `state <lane> open` (the old name, stored as `queued`) |
| `running` | the hooks' `start` and `prompt`; `start` (its first commit, note `starting`); `state` |
| `waiting` | the hooks' `ask`; `ask`; the turn-end hook at the budget; `state` |
| `idle` | the turn-end hook; `return` to a lender whose session is there |
| `paused` | `lend` (the lender) |
| `stopped` | `state`; `finish --stop`; the hooks' `end` |
| `lost` | the beat, and the same check run by any writing `lanex` on the lane's host |
| `done` | `finish` |

`question=` and `asked=` are removed by every write that leaves `waiting`. `session=`, `boot=`, `pid=` are
removed when the state becomes `queued`, `stopped`, `lost` or `done`. A queued lane's reason is worked out when
it is shown and never stored.

### `reservations/<id>`

A record. `<id>` is `r<n>`, `n` the smallest whole number from 1 with no file. It is removed by `unreserve`, and
by any writing `lanex` once `until=` is past.

| Key | Value |
|---|---|
| `thing` | the thing |
| `for` | a lane, or `owner` |
| `from` | when it starts (missing: at once) |
| `until` | when it ends (missing: until `unreserve`) |
| `why` | a text |

### `coordinator`, `coordinators/<since>-<n>`

A record, and the folder of its earlier versions. Written by `coordinator set`, which first moves the file
`coordinator` to `coordinators/<its since without colons>-<n>` (`n` from 1: the next free, for two sets in one
second), then writes the new one. A missing file reads as "none set".

| Key | Value |
|---|---|
| `session` | the session's id (`^[A-Za-z0-9][A-Za-z0-9_.:-]*$`) |
| `since` | when it was set |
| `host` | the host that set it |
| `note` | free text, left out when empty |

### `closed/<date>-<lane>`

The lane's record as it was when it was closed (`<date>` the UTC day, `2026-12-07`; a second lane of that name on
one day gets `-2`, `-3`), plus:

| Key | Value |
|---|---|
| `ended` | when it was closed |
| `held` | what it held and for how long, joined by `, `: `<thing> <seconds>` |
| `time` | the seconds spent in each state, joined by `, `: `<state> <seconds>` |

Written by `close` (by hand, or by the tidying of any writing `lanex` on the lane's host). Never changed after.

## The write step

Every command that changes the board does exactly this, inside `$LANEX_HOME/board`, with the local lock
(`$LANEX_HOME/lock`, below) held. Whatever ends a write but a push that landed, the clone goes back to
the board as last fetched (the ref `refs/lanex/fetched` in the clone, set by every fetch and every push that
landed), files and all: a write that failed leaves no commit or file to show in a read or to go out later.

1. Send what is in `$LANEX_HOME/pending` first (each as a write of its own, by these same steps)
2. Read `primary` from the local copy; find that remote's URL in `$LANEX_HOME/remotes`. Unknown name: exit 3
3. `git fetch <primary> main`, under the fetch timeout (5 s). It fails: the primary may have moved, so each
   other remote is fetched; one whose `primary` names itself, set by a commit the local copy does not hold
   (`git log -1 FETCH_HEAD -- primary`, not an ancestor of `refs/lanex/fetched`), is **followed**: its main
   becomes the local copy, `lanex: <old> does not answer; <name> is the primary now, followed` on stderr, and the
   step starts again at 2. A commit the copy holds is old news (a remote that missed a switch back) and is not
   followed. None followed: **the write is refused, exit 3**, with `lanex: the board's primary <name> is not
   reachable; nothing written`. Never a commit against a copy
4. `git reset --hard FETCH_HEAD`. If `primary` in what was fetched names another remote, start again at 2
5. Check the command's condition against these files (the claim file does not exist; the lane is `queued` and
   its reason `ready`; ...). It does not hold: nothing is committed; exit 1 with the command's message
6. Change the files; `git add -A`; one commit, its subject and author as below. Nothing changed: no commit, the
   command is done
7. `git push <primary> HEAD:main`, under the timeout
8. The push is refused because the remote has moved (not a fast-forward; or another push holding the remote's
   ref at that moment: `[remote rejected]` with `incorrect old value`, `cannot lock ref`, `failed to update ref`):
   again from 3, at most **5 times** in all; then exit 3 with `lanex: the board kept moving; nothing written, try
   again`. Refused by the primary any other way (a hook, permissions): exit 3, nothing written. The push did not
   finish (a timeout, a broken connection): the receiving side may still take the commit, so the primary is
   fetched once a second for 15 s; the commit there is a write done; else exit 3 with `lanex: the push to the
   board's primary <name> did not finish; it may still be written: lanex list shows`. Push timeout: 10 s
9. Pushed: for every other remote in `remotes`, `git push <remote> HEAD:main` under the timeout. A failure is
   one line on stderr (`lanex: warning: <remote> not updated`) and changes no exit code; a later write brings
   that remote up to date

A command makes one commit for what it was asked to do. Before it, the same command may make commits of their
own for housekeeping on its host, each by these steps: pending writes (1), lanes found lost, `done` lanes
closed, reservations that ended.

**Reading** (the board, `list`, `show`, `next`, the reasons): `git fetch <primary> main` under the timeout and
`reset --hard`; when that fails, a primary that moved is followed as in the write's step 3 (the read is then
not stale); else the same from each other remote in the order of `remotes`; when all fail, the
board as last fetched (`refs/lanex/fetched`). Whenever the primary did not answer, the first line of the output is
`board as of <time>: primary not reachable` (`<time>` the newest commit's time in what is shown), and the exit
code is not changed by it.

## The journal

`git log` on `main` is the journal. A commit's **subject** is `<verb> <lane> [<object>]`: three words at most,
separated by one space; `<lane>` is `-` when the command is about no lane. Nothing else is in the message.

| Subject | Written by |
|---|---|
| `setup -` | `setup`, on an empty remote |
| `migrate -` | `migrate` |
| `primary - <remote>` | `primary` |
| `doctor -` | `doctor`, when it merged |
| `thing-add - <thing>` | `thing add` |
| `thing-rm - <thing>` | `thing rm` |
| `coordinator - <session>` | `coordinator set` |
| `limit - <key>` | `limit` |
| `claim <lane> <thing>` | `claim` |
| `release <lane> <thing>` | `release` of a claim that was not lent (`<lane>`: who held it) |
| `open <lane>` | `open` |
| `state <lane> <state>` | `state` |
| `close <lane>` | `close`, by hand or by tidying |
| `queue <lane>` | `queue` (an array: one commit, `<lane>` the array's name) |
| `plan - <plan's slug>` | `plan` |
| `hold <lane>`, `unhold <lane>` | `hold`, `unhold` (a plan: `hold - <plan's slug>`) |
| `start <lane>` | `start`: the lane's `host=`, `started=`, `running`, and every claim it needs, in one commit |
| `start-failed <lane>` | `start`, when the worktree, the prolog or the starter failed: the claims of that start released, `queued`, `hold=1`, the note says why |
| `finish <lane>` | `finish`: the claims released, `done` or `queued` |
| `finish <lane> stopped` | `finish --stop` |
| `ask <lane>` | `ask` |
| `spent <lane>` | `spent` |
| `lend <lane> <thing>` | `lend` (`<lane>`: the lender) |
| `return <lane> <thing>` | `return`, and `release` of a lent thing (`<lane>`: the borrower) |
| `pass <lane> <thing>` | `pass` (`<lane>`: who gave it) |
| `reserve <for> <thing>` | `reserve` |
| `unreserve <for> <thing>` | `unreserve`, and a reservation that ended |
| `hook-start <lane>`, `hook-ask <lane>`, `hook-prompt <lane>`, `hook-turn-end <lane>`, `hook-end <lane>` | `hook <event>`, at once or from `pending` |
| `lost <lane>` | `beat`, and the same check in any writing `lanex` |
| `hand - <text>` | a human's own commit (the subject asked of him; any other is read as this) |

`merge`, `log`, `list`, `show`, `next`, `report`, `ui`, `beat` (but for `lost`) and `tick` (but for the starts
and the housekeeping it runs) write no commit.

**The author** of every commit is who made it: name `<lane>`, email `<lane>@<host>`: the calling lane (`owner`
for the owner; `-` when the command found no lane and needs none) and the host it ran on. The committer is the
same. The commit's time is the clock's.

## The beat

`lanex beat` on a host pushes one ref to the primary, **`refs/beats/<host>`**, by force
(`+<blob>:refs/beats/<host>`): it points at a blob, not a commit, so no history grows. The blob is a record:

| Key | Value |
|---|---|
| `time` | when the check ran |
| `boot` | the host's boot id (`$LANEX_BOOT_ID`, else the kernel's `/proc/sys/kernel/random/boot_id`) |
| `lanes` | the lanes whose session was found alive on this host, separated by spaces |

A reader fetches `refs/beats/*` with the board (`+refs/beats/*:refs/beats/*`). For a lane with `session=` on a
host:

- the host's beat is **fresh** (its `time` is less than 6 minutes behind the reader's clock, or ahead of it) and
  names the lane: alive
- fresh, newer than the lane's `since=`, and does not name it: lost (shown as such; written `lost` only by that
  host). A beat older than the lane's `since=` has not looked at it yet: alive
- not fresh, or no beat: the stored state is shown with `<host> silent since <time>` (`<host> silent (no beat)`
  when the host never beat: no timer there yet)

A lane is **alive on its host** when the host's boot id equals `boot=` and the process `pid=` exists; a lane with
`started=` and no `session=` is given two minutes from `started=` and is then lost (`note=never started`). A boot
id that changed gives `note=host restarted`; a process that is gone, `note=session gone`. A lane with no `pid=`
(`hooks.md`, "The session's process") is judged by the boot id alone. A lost lane keeps its claims.

## `$LANEX_HOME`

The host's own files, in `${LANEX_HOME:-$HOME/.local/state/lanex}`. None is in the board.

| File | What |
|---|---|
| `board/` | the clone of the board. Only `lanex` works in it; anything else there is lost at the next read |
| `remotes` | `<name> <URL>` per line, in the order reads fall back |
| `repos` | `<name> <path>` per line: the main checkout of each repo this host has. Added to by `open --repo <path>` |
| `starter` | one line: a command. `start` runs it with four arguments: the lane, the worktree, the model, the first message's file |
| `pending` | writes a hook could not send, one per line, fields separated by tabs: the time, the hook's event, the lane, the host, the state the lane was in, then `key=value` for each field of the event. Sent by the next write (step 1) and by every read; one whose lane is no longer in that state, or no longer on that host (but for a `start`), is dropped. A flush first moves the file to `pending.sending` (a hook's append meanwhile starts a new `pending`); the first line that cannot be sent goes back, with the rest, in front of the new file. A line that cannot be read is dropped |
| `lock` | an empty file, locked (`flock`) by a `lanex` for as long as it works in `board/`: two sessions on one host share the clone. A hook that does not get it within its deadline writes to `pending` (appending needs no lock) |
| `messages/<lane>` | the first message `start` wrote |
| `cost/<session id>` | the cost the status line last gave (`hooks.md`), one amount |
| `bin/` | the binaries the launcher fetched, `lanex-<version>` |

The old script's `things`, `claims/` and `lanes/` in the same folder are read once by `migrate` and left as they
are.

## Mending by hand

```
cd "${LANEX_HOME:-$HOME/.local/state/lanex}/board"
git pull <primary> main            # what is there now
$EDITOR lanes/<lane>               # or: git rm claims/<thing>
git commit -am "hand - <what and why>"
git push <primary> HEAD:main       # refused: someone wrote meanwhile; pull and do it again
```

Not while a `lanex` runs on the same host (it resets the clone); the push is the same atomic step `lanex` uses,
so a hand's write and a command's never both win.
