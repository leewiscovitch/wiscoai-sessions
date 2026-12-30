# `lanex`: the commands

Part of the contract (with `format.md` and `hooks.md`): every command, its arguments, what it prints and how it
exits. An implementation of `lanex` behaves exactly so; the shell tests check it. A change to a command changes
this document in the same commit. In the examples `$` is the prompt; names are neutral (`host-a`, `pool1`, lanes
`one` and `two`).

## For every command

- **Exit codes:** 0 done; 1 refused (held, none free, not held, not ready, dirty, unmerged, a conflict, a failed
  check); 2 usage, or an unknown name; 3 its own state failed (the board out of reach for a write, git failed, a
  file that cannot be read)
- **Output:** what a command is asked for goes to stdout; every message goes to stderr as one line starting
  `lanex: `. The one exception, kept from the script: the holder's line of a refused `claim` goes to stdout
  without the prefix
- **The lane a command means,** when not given: `$LANEX_LANE`, else the lane whose worktree on this host holds
  the current folder, else exit 2 with `lanex: which lane? --lane <name>`. It never guesses. The owner's lane is
  `owner`; every caller is trusted
- **Names** match `^[a-z0-9][a-z0-9-]*$`; another is exit 2 with `lanex: bad <lane|thing|pool|slug> name
  '<name>'`. A text's newlines and tabs become spaces
- **Unknown:** `lanex: unknown command '<x>'`, `lanex: unknown option <x>`, `lanex: unknown lane '<x>'`,
  `lanex: unknown thing '<x>'`, `lanex: unknown pool '<x>'`; each exit 2. A missing argument prints the command's
  usage line, `lanex: usage: lanex ...`, exit 2
- **A write** follows `format.md`'s write step. The primary out of reach: exit 3,
  `lanex: the board's primary <name> is not reachable; nothing written`. A read then prints
  `board as of <time>: primary not reachable` as its first line and goes on
- **No board on this host:** exit 3, `lanex: no board in <LANEX_HOME>; run lanex setup`
- **The environment,** read by every command: `LANEX_HOME` (the host's folder), `LANEX_LANE` (the calling
  lane), `LANEX_HOST` (the host's name), `LANEX_BOOT_ID` (the boot id), `LANEX_NOW` (the clock, RFC 3339),
  `LANEX_RELEASE_URL` (where the launcher fetches), `COLUMNS` (the width, when there is no terminal to ask); `LANEX_DISPLAY_TZ` (the zone of a time shown to a
  person); `merge` sets `LANEX_CHECK_SINCE` for `.lanex/check` on a retry and `LANEX_CHECK_FAILED` always ("The retry"
  and "What failed" there); and
  two seams for tests only: `LANEX_SESSION_PID`, the session's process id that `hook start` records (in place of
  the search of `hooks.md`, "The session's process"); and `LANEX_BEFORE_PUSH`: a shell command a write runs once, after its commit and before
  its first push, without that variable in its environment (a test puts another host's write there, so the push
  loses the race and the write step's retry is seen)
- `lanex --version` prints `lanex <version>`; `lanex --help` and `lanex help` print one usage line per command

## The nine old commands

Their arguments, messages and exit codes are the bash script's (`bin/lanex`, later `bin/lanex-bash`), copied
here from its text and from a run of each. What differs on the git store is marked **new**.

### `lanex claim <thing> [--lane <lane>] [--for "<text>"]`, `lanex claim --any <pool> [...]`

Claims one thing for the lane; with `--any`, the first free thing of the pool in the order of `things`, and
prints its name.

```
$ lanex claim --any pool1 --lane one --for "the install"
host-a
$ lanex claim host-a --lane two
host-a is held by one since 2026-12-07T21:32:26Z for the install
```

| Case | Exit | Prints |
|---|---|---|
| claimed | 0 | nothing; with `--any`, the thing's name |
| held | 1 | stdout: `<thing> is held by <lane> since <since> for <for or ->` |
| the pool has no free thing | 1 | `lanex: no free thing in pool <pool>` |
| both a thing and `--any` | 2 | `lanex: a thing or --any <pool>, not both` |
| two things | 2 | `lanex: one thing at a time` |
| `--lane`, `--for`, `--any` without a value | 2 | `lanex: --lane needs a name`, `--for needs a text`, `--any needs a pool` |

**New:** inside a running reservation for another lane: exit 1, `<thing> is reserved for <x> until <until or
-> (<id>)` on stdout. Claimed while a reservation is still to start: exit 0, and on stderr `lanex: <thing> is
reserved for <x> from <from>`. `--any` skips a thing reserved for another. A claim that lost the push to another
host's claim reads the board again and answers as "held".

### `lanex release <thing>`

Frees a claim, from any lane. Prints nothing. Not held: exit 1, `lanex: <thing> was not held`. **New:** a lent
thing is returned to its lender (`return`, below).

### `lanex list`

One line per thing in the order of `things`, the names padded to the longest:

```
host-a  one  2026-12-07T21:32:26Z  the install
host-b  free
camera  free
```

`<thing>  <lane>  <since>  <for or ->`, or `<thing>  free`. **New:** a lent thing's line ends
`  (lent by <lender>)`; a free thing with a reservation ends `  (reserved for <x> from <from>)`.

### `lanex open <lane> --repo <path|name> [--task "<text>"] [--model <m>] [--needs "<text>"]`

Makes the worktree `<repo's path>-<lane>` on a new branch `<lane>` from `main`, the lane's record (`queued`, not
held, note `no session yet`, `host=` this host), runs the repo's `.lanex/open <worktree>` when it is there, and
prints the worktree's path.

| Case | Exit | Prints |
|---|---|---|
| made | 0 | the worktree's path |
| the lane exists | 1 | `lanex: lane <lane> exists` |
| the branch exists | 1 | `lanex: branch <lane> exists` |
| the folder exists | 1 | `lanex: <worktree> exists` |
| not a main checkout | 2 | `lanex: <path> is not a git repo's main checkout` |
| git or `.lanex/open` failed | 3 | `lanex: git worktree add failed`, `lanex: .lanex/open failed in <worktree>` |

**New:** `--repo` takes a name of `$LANEX_HOME/repos` or a path; a path's last part becomes the name and the
map gets its line when new (a name that already maps to another path: exit 1, `lanex: repo name <name> is
<other path> here`; a name not in the map and no such folder: exit 2, `lanex: unknown repo '<x>'`). A lane
command on a host whose `repos` lacks the lane's repo: exit 3, `lanex: lane <lane>: its repo <name> is not in
<LANEX_HOME>/repos on this host` (`log`: `lanex: the repo <name> is not in <LANEX_HOME>/repos on this host`). The state was `open`; it is `queued`.

### `lanex state [<lane>] <state> ["<note>"] [--quiet-until <time>]`

Sets the lane's state, note and time. Prints nothing. The states: `queued`, `running`, `waiting`, `idle`,
`paused`, `stopped`, `lost`, `done`, and `open` (stored as `queued`). A session sets `stopped`, `waiting` and
`running` itself; the others are there for mending. A first argument that is a state's name is the state, not a
lane.

| Case | Exit | Prints |
|---|---|---|
| no state | 2 | `lanex: usage: lanex state [<lane>] <state> ["<note>"]` (**new** text: the script named four states) |
| not a state | 2 | `lanex: bad state '<x>'` |
| more than a note | 2 | `lanex: too many arguments` |

**New:** `stopped`, run on the lane's host, first pushes the lane's branch to `origin` and stores `pushed=`; a
push that fails is a warning (`lanex: warning: <lane> not pushed`) and the state is still set. `waiting` with a
note stores the note as `question=` too.

**New** (both lanex, 2026-12-16): `--quiet-until <time>`, anywhere among the arguments, with `running` only: the
lane starts a long run that makes no tool call (a background command), and `bin/lanex-watch` says no `QUIET` for it
until then. `<time>` is `<n>m` or `<n>h` from now, or a UTC time `YYYY-MM-DDTHH:MM[:SS]Z`; stored as
`quiet_until=<UTC time>`. Every later `state` write without it drops it (the Go lanex's other writes, when they
leave `running`).

| Case | Exit | Prints |
|---|---|---|
| with another state | 2 | `lanex: --quiet-until goes with running` |
| not such a time | 2 | `lanex: bad time '<x>'` |
| no value | 2 | the usage line |

### `lanex lanes`

`<lane><TAB><worktree><TAB><state>` a line, for each lane with a worktree, by name; nothing else, for programs
(`lanex-msg`'s `inbox/.lanes`, `msg.md`). An argument: exit 2 and the usage line. In the bash `lanex` only so far: the
Go one needs it before the switch (until then `lanex-msg` falls back to `lanex show`, a call a lane).

### `lanex show [<lane>]`

```
repo=repo
task=Task 1: try it
model=opus
needs=any pool1
state=running
note=Task 1
since=2026-12-07T21:32:27Z
session=abc123
host=host-a
worktree=/home/user/repo-one
branch=one
claims:
host-a is held by one since 2026-12-07T21:32:26Z for the install
commits not on main:
1a2b3c4 the commit's subject
newest log entry:
/home/user/repo-one/docs/log/2026-12-07-2132-one-my-slug.md
```

The record's keys as `format.md` orders them; then **new** worked-out lines: `worktree=` (`-` when this host has
not the repo), `branch=`, for a queued lane `reason=`, for a lane with a session `alive=` (`yes`, `lost`,
`silent since <time>`); then the three sections as the script prints them (`newest log entry:` followed by the
path or `-`; the last two are empty on a host without the worktree). The script's `repo=` held a path.

### `lanex merge [<lane>] [--no-wait] [--allow-check-change]` (also `--lane <lane>`)

Rebases the lane onto `origin/main` (no `origin`: `main`), runs its `.lanex/check`, pushes it to `main`,
fast-forwards the main checkout. Writes nothing on the board. Every message is on stderr.

**The check guard.** After the rebase, before the check runs, the lane's `.lanex/check` (as it will be merged) is
held against `origin/main`'s: refused when it is missing or not executable where `origin/main` has one, when it is
empty or only comments and blanks, or when it has under half the lines of `origin/main`'s (only where that has 10
or more: a rewrite keeps most of a file, an accident empties it). A repo with no check at all merges as before.
`--allow-check-change` passes it, for a deliberate rewrite. (An accident deleted a whole check and the empty file
passed, so merges ran no checks.)

**The merge lock.** After the lane's own checks (its branch, clean) and before anything else, `merge` takes the
repo's merge lock: an exclusive `flock` on `<git dir of the main checkout>/lanex-merge.lock`, held through the
fetch, the rebase, the check, the push and the fast-forward of the main checkout, and let go at exit (never
before the main checkout is up to date). `lanex push` takes the same lock,
so per repo and host one merge or push to `main` runs at a time and the others queue. The file holds `pid=`,
`lane=`, `cmd=` (`merge` or `push`) and `since=` (UTC) of its holder, and is emptied when it lets go. A second
caller waits (checking each second) and says so once; with `--no-wait` it refuses at once instead. A holder whose
`pid=` no longer runs is taken over, even while the `flock` is still held (by an orphaned child); a free `flock`
whose file names a live `lanex` that is not the caller (one that took over) is still waited for. The script
closes the lock's descriptor for the check and git's network calls; the Go `lanex` opens it close-on-exec.

**The retry.** When the push is refused and a new fetch shows `origin/main` moved (a push that bypassed the lock:
another host or clone), the lane is rebased again and, the rebase clean, `.lanex/check` is run again with
`LANEX_CHECK_SINCE=<the origin/main the last check passed on>` in its environment, then pushed again; at most 2
retries. `LANEX_CHECK_SINCE` is a hint: a project's check may run only what the commits since it touch; a check that
ignores it simply runs again. The first check runs with it unset. A refusal while `origin/main` did not move is not
retried.

**What failed.** Every check runs with `LANEX_CHECK_FAILED=<LANEX_HOME>/checks/<lane>` in its environment: a file
the check owns. A check that runs only part of itself writes there what failed (its own format) and reads it at its
start, so the next `merge` runs that part again whatever else the paths select: a fix made after a failed check is
checked by what failed, not only by what its own commit touched. `merge` removes the file once the lane is merged,
`close` with the lane. A check that ignores it loses nothing. (The bash `lanex` only, so far.)

**The fast-forward.** After the push the main checkout is fast-forwarded to the lane. When it cannot (a commit was
made on `main` meanwhile, which no lock guards, or `origin/main` moved), `merge` fetches; when the lane is
contained in `origin/main` it fast-forwards to `origin/main`, or, when `main` holds commits of its own, replays them
onto `origin/main` (`lanex: main in <repo> holds commits of its own; replaying them onto origin/main`; they stay
unpushed for `lanex push`). Not contained: exit 3.

**Stale commits.** Before its rebase, `merge` leaves out the lane's commits (not merges) whose change is on
`origin/main` already under another hash: the same lines added and removed in the same files (`git patch-id
--stable` of the patch without context, `-U0`), looked for among `origin/main`'s commits since that commit's fork
point. A lane holds them when an older copy of itself comes back into it (a job ran on `origin/<lane>` as it was
before a merge, and its head was merged into the lane): git's own skip compares patches with their context, and a
merged commit whose context moved would be replayed and conflict. It says `lanex: leaving out <n> commit(s) already
on main by their change (an older copy of the lane):` and one `  <short> <subject>` line each, then rebases with
those dropped (`git rebase -i --empty=drop`, its todo edited, nothing asked). The bash `lanex` only, so far.

**A failed rebase** (here and in `push`) never goes on: it is aborted, the command exits 1 and git's own words
(naming an untracked or changed file in the way) are printed; a conflict names its files as before.

| Case | Exit | Prints |
|---|---|---|
| merged | 0 | `lanex: <lane> merged into main and pushed; once the lane is done: cd <repo> && lanex close <lane>` (without ` and pushed` when there is no `origin`) |
| nothing to merge | 0 | `lanex: nothing to merge, <lane> is on <base>; the main checkout is at it` |
| the lane is dirty | 1 | `lanex: the lane is dirty, commit or remove first:` and its files, one per line |
| the worktree is off its branch | 1 | `lanex: <worktree> is not on branch <lane>` |
| the main checkout is not on `main` | 1 | `lanex: the main checkout <repo> is on '<branch or a detached HEAD>', not main` |
| the main checkout is dirty | 1 | `lanex: the main checkout <repo> is dirty:` and its files |
| `main` has commits `origin` lacks | 1 | `lanex: main in <repo> has unpushed commits; push or drop them first` |
| the rebase conflicts | 1 | `lanex: the rebase onto <base> conflicts, nothing changed; in:` and the files; the rebase is aborted |
| the rebase is refused without a conflict (an untracked file in the way, any other failure) | 1 | `lanex: the rebase onto <base> was refused, nothing changed; git said:` and git's message, which names the files |
| the check is missing, not executable, empty or shrunk | 1 | `lanex: merge: <path> <is missing (<n> lines on <base>) \| is not executable \| is empty or only comments \| shrank from <n> to <m> lines against <base>>; nothing merged (a deliberate rewrite: lanex merge --allow-check-change)` |
| the check fails | 1 | `lanex: .lanex/check failed, nothing merged` |
| waiting for the lock | - | `lanex: waiting for <holder>` once, then goes on when it is free; `<holder>` is `the merge of <lane> (since HH:MM <zone>)`, `the push of main (since ...)` or `another merge or push` (an empty file); the time in `LANEX_DISPLAY_TZ` (America/New_York when unset) |
| the lock is held, `--no-wait` | 1 | `lanex: busy: <holder> holds the merge lock; nothing done (--no-wait)` |
| the lock's holder is gone | - | `lanex: the merge lock's holder (pid <pid>) is gone; taking it over`, then goes on |
| main moved during the check | - | `lanex: main moved during the check (a push that bypassed the lock); rebasing <lane> and checking again (retry <n> of 2)`, then the rebase (its conflict as above), the check, the push |
| the push is refused (after 2 retries, or `origin/main` did not move) | 1 | `lanex: the push of <lane> to main was refused (main moved?); run lanex merge again` |
| git failed | 3 | `lanex: git fetch failed`, `lanex: the main checkout could not fast-forward to <x>`, `lanex: lane <lane>: its worktree <path> is missing`, `lanex: the rebase was aborted but the lane is not at <commit>: look at <worktree>`, `lanex: cannot open <lock file>`, `lanex: cannot write <lock file>` |

**New:** on a host that is not the lane's (`host=`): exit 1, `lanex: lane <lane> is on <host>`.

### `lanex push [main|HEAD] [--no-wait]`

For a session's small direct commit to `main` in a main checkout (a doc, a log entry): run there, on `main`.
Takes the merge lock (as `merge` above: waits, `--no-wait`, a gone holder taken over; `lane=` is `$LANEX_LANE` or
`-`, `cmd=push`), then fetches, rebases `main` onto `origin/main` (`git pull --rebase`) and pushes; a refused push
is fetched, rebased and pushed again, at most 2 retries. No check is run: that is the caller's business. Needs no
board. Every message is on stderr.

| Case | Exit | Prints |
|---|---|---|
| pushed | 0 | `lanex: main pushed (<n> commit(s))` |
| nothing to push | 0 | `lanex: nothing to push, main is at origin/main` (the checkout fast-forwarded to it) |
| not in a main checkout (a worktree, no repo) | 1 | `lanex: lanex push runs in a main checkout on main; <folder> is not one` |
| not on `main` | 1 | `lanex: the main checkout <repo> is on '<branch or a detached HEAD>', not main` |
| dirty beyond the commit | 1 | `lanex: the main checkout <repo> is dirty:` and its files |
| no `origin` | 1 | `lanex: <repo> has no origin; nothing to push` |
| the lock is held, `--no-wait` | 1 | `lanex: busy: <holder> holds the merge lock; nothing done (--no-wait)` |
| the rebase conflicts | 1 | `lanex: the rebase onto origin/main conflicts, nothing changed; in:` and the files; aborted, the commit kept |
| the rebase is refused without a conflict | 1 | `lanex: the rebase onto origin/main was refused, nothing changed; git said:` and git's message |
| the push is refused 3 times | 1 | `lanex: the push of main was refused (main moved?); run lanex push again` |
| an argument other than `main`, `HEAD`, `--no-wait` | 2 | `lanex: usage: lanex push [main|HEAD] [--no-wait] (main only, from its main checkout)`; another option: `lanex: unknown option <x>` |
| git failed | 3 | `lanex: git fetch failed`, `lanex: the main checkout could not fast-forward to origin/main`, the lock file's |

### `lanex close [<lane>]` (also `--lane <lane>`)

Removes the worktree, the branch (on `origin` too) and the lane. Prints nothing, but for the superseded copies
below. Run from outside the worktree. Refused, every reason on its own line after `lanex: lane <lane> not closed:`,
exit 1:

```
claim held: <thing> (lanex release <thing>)
dirty: <file>, <file>
elsewhere: <worktree> is not on branch <lane> (git -C <worktree> switch <lane>)
unfinished: a <rebase|MERGE_HEAD> stopped in <worktree>
ignored files that close would delete: <file>, <file>
unmerged: <n> commit(s) of <lane> not on main (lanex merge <lane>)
pushed: <n> commit(s) of origin/<lane> not on main: <sha> (<file> <file>), <sha> (...)[; <m> superseded (their files' content is in main's history)]
  look: git -C <repo> log -p main..origin/<lane>; if none of it is wanted: git -C <repo> push origin --delete <lane>, then lanex close <lane>
```

**`origin/<lane>` and a rebase** (lane stability, 2026-12-16). `lanex merge` rebases, so `origin/<lane>` is
compared with main by patch (`git cherry main origin/<lane>`). A commit marked `+` there is then looked at file by
file, in main's history since that commit's merge base with main: a file is on main when a commit there changes it
by the same patch (`git patch-id --stable` of that file's diff alone), or leaves it with the very content the
commit left (the same blob), or the commit deleted it and main does not hold it. A commit whose every file is on
main is a **superseded** pre-rebase copy (a lane rebased, then edited later, and its old tip merged back into
`origin/<lane>`; lane netbox's close found 10, each file on main in a newer form, and the owner deleted the branch
by hand). Only superseded copies: the close goes on and says so on stderr, `lanex: origin/<lane>: <m> commit(s)
not on main by patch are superseded, each file's content in main's history: <sha> <sha>`. Any other commit
(a file main never held so, a commit with no parent) is real work: refused as above, each such commit with at most
five of its files, and the two commands for the owner. Conservative: content main had and then changed counts as
seen; anything else refuses.

Ignored files matching a line of the main checkout's `.lanex/disposable` (globs) are removed with the worktree.
From inside the worktree: exit 1, `lanex: run close from outside <worktree>`. git failed: exit 3.

**New:** the record is not deleted but moved to `closed/<date>-<lane>` with `ended=`, `held=`, `time=`. On a
host that is not the lane's: exit 1, `lanex: lane <lane> is on <host>`; with `--gone` (the host is dead, the
owner's word) only the record is moved and the claims' check is kept.

### `lanex log <slug> [--lane <lane>]`

Prints `<worktree>/docs/log/<UTC date>-<HHMM>-<lane>-<slug>.md` and makes the folder. A slug starting with
`<lane>-` loses it. Two slugs: exit 2, `lanex: one slug`. Writes nothing on the board.

## The board

### `lanex`, `lanex --wide`, `lanex --json`

```
LANE     STATE    AGE  MODEL   HOLDS   WHAT
pxe      running  2h   opus    host-b  Task 4: installs end to end
layout   waiting  12m  sonnet  -       ? wipe host-c?
old      lost     3h   opus    host-a  host-a silent since 14:02
console  queued   1h   fable   -       (needs host-d: held by owner) serial over the wire
docs     queued   5m   sonnet  -       (held) plan docs, Task 2
owner    held     1d   -       host-d  trying the panel keys

questions: layout (12m): wipe host-c?
free: host-e, camera     reserved: host-d for console from 18:00
```

- **Columns,** two spaces apart, each as wide as its longest value: `LANE` (at most 16), `STATE`, `AGE`,
  `MODEL`, `HOLDS` (the lane's things joined by `,`, at most 24), `WHAT` (what is left of the width, never less
  than 10). A value over its width is cut and ends in `…`, never inside a character. An empty value is `-`
- **The width:** the terminal's; without a terminal `$COLUMNS`, else 80. Every lane is one line at any width
  (the example above is 89 cells: at 80 its `console` line ends `serial ove…`). When the last column would get
  less than 10, the others are cut first, in this order and down to these widths: `HOLDS` (3), `MODEL` (3),
  `STATE` (4), `LANE` (5); every line below the table is cut to the width too
- **AGE,** from `since=`: `45s`, `12m`, `2h`, `1d` (rounded down; never negative: a time ahead of the clock is
  `0s`)
- **WHAT:** `waiting`: `? <question>`; `queued`: `(<reason>) <task>`; `lost`: the note; a lane whose host is
  silent: `<host> silent since <HH:MM>`; `paused`: the note; else the note, or the task when there is none
- **The reasons,** the first that holds: `held`; `after <x>`; `needs <thing>: held by <lane>`; `needs <thing>:
  reserved for <x> from <HH:MM>`; `no slot on <host>` (or `no slot in <repo>`); `budget (day)`; `ready`; for a
  lane that needs `owner`: `ready (the owner starts it)`. A lane that needs `any <pool>` with nothing of it free:
  `needs any <pool>: none free`. A reservation with no `from=` shows `from now`
- **The order:** `running`, `waiting`, `idle`, `paused`, `stopped`, `lost`, `queued` (in start order, `next`'s),
  `done`; inside a state the oldest first. Then, as the script does, one row for each lane name that holds a
  claim and has no record (the owner's): state `held`, the claim's age, model `-`, WHAT the claim's `for`
- **An array** is one row: its name, the state of the furthest-behind part, WHAT `<n>/<m> done` and the other
  states counted (`2 running, 1 queued`)
- **Below,** after an empty line: `questions: <lane> (<age>): <question>` for every open question, the oldest
  first, joined by `; ` (the line is left out when there is none); `free: <things joined by ", ">` (or `-`),
  and on the same line after five spaces `reserved: <thing> for <x> from <HH:MM>` for every reservation, joined
  by `; ` (left out when there is none). Times here are the reader's local time
- `--wide` cuts nothing and uses no width
- `--json` prints one object:

```
{"format": 1, "as_of": "<time>", "stale": false, "primary": "<remote>", "host": "<this host>",
 "lanes": [{"lane", "state", "reason", "since", "age_s", "repo", "task", "model", "needs", "note",
            "holds": ["<thing>"], "host", "session", "alive", "question", "asked", "plan", "task_id",
            "after": ["<x>"], "hold": false, "priority": 0, "budget", "spent", "where", "array", "pushed"}],
 "things": [{"thing", "pools": ["<pool>"], "lane", "for", "since", "host", "lender", "until"}],
 "reservations": [{"id", "thing", "for", "from", "until", "why"}],
 "questions": [{"lane", "question", "asked"}],
 "beats": [{"host", "time", "boot", "lanes": ["<lane>"], "fresh": true}],
 "limits": {"<key>": "<value>"}}
```

  Every key is always there; a value that is not set is `""` (texts, times, amounts: amounts are strings as
  stored), `[]`, `false` or `0`. `reason` is the reason's text for a queued lane, else `""`. `alive` is `yes`,
  `lost`, `silent` or `""` (no session). The lanes are in the board's order, the things in the order of `things`.

### `lanex coordinator set <session-id> [--note "<text>"]`, `lanex coordinator [--history|--line]`

- `set` writes the current coordinator (`session`, `since` now, `host`, `note`) and keeps the one before it as
  history (`format.md`, `coordinator`). A bad id, no id, a second word, `--note` with no text: exit 2. Journal:
  `coordinator - <session>`
- Bare: the current one, four lines `session=<id>`, `since=<time>`, `host=<host>`, `note=<text>` (no `note=` line
  when empty), exit 0; none set: `lanex: no coordinator set`, exit 1. With the primary out of reach, the local copy,
  its first line saying so
- `name [<new>]`: bare, prints the coordinator's name (default `kord`); with a word, sets it (letters, digits, `-`,
  at most 32; else exit 2). The name is a per-deployment setting kept in the state folder (`coordinator-name`), the
  session's title is `<name> YYYYMMDD_XX` (`rules/coordinator.md`). The bare show ends with `name=<name>`. The bash
  `lanex` keeps it on this host only
- `--history`: one line per coordinator, newest first, the current one first: `<since> <session> <host> <note>`;
  none set: exit 1
- `--line`: the one line `coordinator: <session> (since <time>)`, nothing when none is set, exit 0 and no stale
  line: for the `SessionStart` hook (`hooks.md`). A job runner or another host reads the main host's board the way
  every read does. The bash `lanex` keeps the two files in its own state folder: this host only

## Setting up

### `lanex setup --remote <name> <URL> [--primary]`

Adds the line to `$LANEX_HOME/remotes` (the same name again replaces its URL) and clones the board from it when
this host has none. An empty remote, with `--primary`: the board is made there (`format` holding `1`, `primary`
the name, an empty `things`), subject `setup -`. Prints `lanex: board at <LANEX_HOME>/board, primary <name>`.

| Case | Exit |
|---|---|
| done, also when nothing was left to do | 0 |
| an empty remote without `--primary` (`lanex: <name> holds no board; make one there with lanex setup --remote <name> <URL> --primary`); `--primary` on a board whose `primary` names another remote (`lanex: the primary is <x>; change it with lanex primary`) | 1 |
| the remote cannot be reached | 3 |

### `lanex thing add <thing> [<pool>...]`, `lanex thing rm <thing>`

`add` appends the line to `things`; for a thing that is there it replaces the pools. `rm` removes the line;
refused (exit 1) while the thing is claimed or reserved: `lanex: <thing> is held by <lane>`, `lanex: <thing> is
reserved (<id>)`. Both print nothing.

### `lanex limit [<key> [<value>]]`

Without arguments prints `limits` as stored; with a key, its value (nothing when unset); with a value, sets it
(an empty value `""` removes it). The keys and their values are `format.md`'s; another key or a value of the
wrong kind is exit 2, `lanex: bad limit '<key>=<value>'`.

### `lanex primary <name>`

The owner's command. Rewrites `primary` in one commit (`primary - <name>`) on this host's newest copy of the board
and pushes it **to the remote named**, which becomes the primary. Prints `lanex: the primary is now <name>`
(also when it already was; then no commit). Commits the new primary lacks go with it (this host's copy is the
newest it knows); a new primary with commits the copy lacks is taken first when it is only ahead. Then the commit
is pushed to every other remote, the old primary among them, so a host that reaches only the old one reads the
switch there and follows (`format.md`, the write's step 4); a remote out of reach is `lanex: warning: <remote> not
updated` and `lanex doctor` brings it up later.

| Case | Exit |
|---|---|
| done | 0 |
| the new primary and this host's copy are apart (`lanex: <name> and this host's copy of the board are apart; run lanex doctor first`) | 1 |
| no name (the usage line); a name not in `remotes` (`lanex: unknown remote '<name>' (not in <home>/remotes)`) | 2 |
| the new primary cannot be reached (`lanex: the remote <name> is not reachable; nothing changed`) | 3 |

A host follows by itself: when its primary does not answer and another remote's `primary` names that remote in a
commit the host's copy does not hold, that remote is the primary from then on (`format.md`, the write's step 3).
The split this leaves open, as the design says: the owner switches while a remote is out of reach, and a host
that reaches only that remote goes on writing there. `lanex doctor` finds it.

### `lanex doctor`

Compares the remotes: fetches each one's main, then prints one line per remote, the primary first
(`<name>  <commit, 7>  <the commit's time>  primary|same|behind <n>|ahead <n>|apart`; `<name>  -  -  not
reachable|empty`), then:

- all the same, or others only behind or empty: they are pushed up to date; exit 0
- a remote has commits the primary lacks (`ahead`, `apart`), in other files than the primary changed since they
  parted: merged in one merge commit (`doctor -`) and pushed to the primary, then to all;
  `lanex: merged <n> commit(s) from <remote>`; exit 0
- the same file changed on both sides: nothing is changed; for each, `lanex: <file> differs: <primary> has
  <lane> since <since>, <remote> has <lane> since <since>` (for a claim, `no claim` for a side without one; for
  any other file the commit that last changed it on each side, `none` for a side without it), then `lanex:
  nothing changed; mend by hand (format.md "Mending by hand"), then lanex doctor`; exit 1. Two remotes with no
  common history: `lanex: <primary> and <remote> share no history`, the same
- the primary out of reach: its line, `lanex: the board's primary <name> is not reachable; nothing changed`, exit 3

It also says: a remote out of reach (its line), one that could not be pushed (`lanex: <remote> not updated:
...`), a `$LANEX_HOME/repos` path that is missing (`lanex: repo <name>: <path> is missing`), the lines of
`pending` (`lanex: <n> pending write(s), the oldest from <time>`). Each makes the exit 1, after the rest is done.
A board `format` newer than this binary: `lanex: the board is format <n>, this lanex reads format <m>; update
lanex`, nothing merged, exit 1. `doctor` sends no pending writes (it reports them).

### `lanex migrate [--from <folder>]`

Once, on the main host, with no lane running, after `setup`. Reads the script's files (`things`, `claims/`,
`lanes/` in `--from`, by default `$LANEX_HOME`) into the board: the things as they are; each claim with `host=`
this host; each lane with `repo=` as the path's last part (the path into `repos`, added there when new), `open` as
`queued`, `worktree=` and `branch=` dropped, `host=` this host, every other key as it is. One commit, `migrate -`.
Prints `lanex: migrated <n> thing(s), <n> claim(s), <n> lane(s)`. The old files are left as they are: the script
reads them until the switch.

| Case | Exit |
|---|---|
| migrated | 0 |
| the board already has a lane, a claim or a thing (`lanex: the board is not empty; nothing migrated`); a lane whose `worktree=` is not `<repo>-<lane>` (`lanex: lane <lane>: its worktree= is '<x>', not <repo>-<lane>; mend <folder>/lanes/<lane> by hand`) or has no `repo=`; two repos of one name, or a name `repos` maps to another path (`lanex: repo name <name> is <path> here`). Nothing is written | 1 |
| no `things` in the folder (`lanex: <folder>/things cannot be read`) | 3 |

## A lane's life

### `lanex queue <lane> --repo <name|path> --task "<text>" [--model <m>] [--needs "<text>"] [--after <x>,...] [--budget <usd>] [--priority <n>] [--where <host>] [--each <pool>|<a>,<b>,...]`

Makes the record only: `queued`, `hold=1`, no worktree. Prints nothing. `--after` takes lanes and plan tasks
(`<plan's slug>#<n>`); an unknown lane there is exit 2. The lane exists: exit 1, `lanex: lane <lane> exists`.

`--each` makes an array: one lane `<lane>-<thing>` per thing of the pool (or per name given), each with
`needs=<thing>` and `array=<lane>`, in one commit. `hold`, `unhold` and `show` take the array's name for all its
parts (`show <array>` prints one line per part: `<lane>  <state>  <age>  <holds>`).

### `lanex plan <file> [--repo <name|path>]`

Reads a plan (below, "A plan's lines") from the current repo and queues one held lane per `Lane:` name, by
default one lane named by the plan's slug (the file's name without its date and `.md`). Each lane's `plan=`,
`task_id=`, `task=` (`Task <n>: <title>`), `model=`, `needs=`, `budget=`, `after=` are those of its first task
that is not ticked. Prints one line per lane: `<lane>  queued  Task <n>: <title>`. A lane of the plan that
exists is left as it is, so a second run changes nothing. An open task without `Model:`: exit 2, `lanex: <file>:
Task <n> has no Model: line`. A plan with nothing open: exit 0, `lanex: <file>: every task is ticked`.

### `lanex hold <lane>|--plan <file>`, `lanex unhold <lane>|--plan <file>`

Sets or clears `hold=` on a queued lane, an array's parts, or every lane of a plan. Prints nothing. A lane that
is not `queued`: exit 1, `lanex: <lane> is <state>, not queued`.

### `lanex start <lane> [--print] [--force]`

Starts a queued lane on this host. In order:

1. **Refused unless its reason is `ready`:** exit 1, `lanex: <lane> not started: <reason>`. A lane that needs
   `owner` is `ready (the owner starts it)` and starts like any other here (only `tick` leaves it alone).
   `--force` (the owner's) skips `held`, `after`, `no slot` and `budget`, never a thing that is held or reserved.
   This host has not the repo, or `where=` names another: exit 1, `lanex: <lane> cannot start on <host>: <why>`
2. **One commit** (`start <lane>`): `host=` this host, `started=` now, `running`, note `starting`, `hold=`
   cleared, and the claim of every thing in `needs=` (`any <pool>` becomes the pool's first free thing; `needs=`
   itself is kept). Another host's `start` got there first: exit 1, `lanex: <lane> is starting on <host>`
3. The worktree: used as it is when there; else made from `origin/<lane>` when that exists, else from `main` as
   `open` does, with `.lanex/open`
4. The repo's `.lanex/prolog <worktree> <thing>...`, when it is there and executable
5. The first message, written to `$LANEX_HOME/messages/<lane>` from the repo's `.lanex/first-message`, else the
   built-in one. In the template `{lane}`, `{worktree}`, `{repo}`, `{task}`, `{model}`, `{things}`, `{plan}`,
   `{task_id}` are replaced by the lane's values
6. The starter: `$LANEX_HOME/starter`'s command, run with the lane, the worktree, the model and the message's
   file. With `--print`, or with no starter: nothing is started

Prints, on stdout, three lines: `worktree=<path>`, `model=<model>`, `message=<file>`.

Steps 3 to 6 failing: one commit (`start-failed <lane>`) releases that start's claims and puts the lane back to
`queued` with `hold=1` and the note `start failed: <why>`; exit 3. The lane counts as started when the hooks'
`start` has reported; one with no session two minutes after `started=` reads `lost`, `never started`.

### `lanex finish [<lane>] [--stop "<note>"]`

Ends the lane's task, on its host. In order:

1. `merge` as above; when the push was refused because `main` moved, it is run again by itself (at most 5
   times). Any other refusal of `merge` is `finish`'s, with its message and exit; nothing else is done
2. The repo's `.lanex/epilog <worktree> <thing>...`, when there. It fails: exit 1, `lanex: .lanex/epilog failed;
   <lane> is merged, its claims are kept`
3. **One commit** (`finish <lane>`): the lane's claims are released (a lent one goes back to its lender, as
   `return`), and the state is `done`; or, for a plan's lane with a next task (the plan read from `main` as just
   merged), `queued` with that task's `task_id=`, `task=`, `model=`, `needs=`, `budget=`, `after=`, the hold as
   it was

Prints `lanex: <lane> finished: done` or `lanex: <lane> finished: queued for Task <n>`.

`--stop "<note>"`: no merge and no epilog; the worktree must be clean (else exit 1, as `merge` says it); the
branch is pushed to `origin` (`pushed=`), the claims are released, the state is `stopped` with the note (commit
`finish <lane> stopped`). Prints `lanex: <lane> stopped, pushed at <commit>`.

### Tidying (no command)

Every writing `lanex`, on its own host and from outside the worktrees concerned, first:

- closes each `done` lane of this host with `close`'s checks (`close <lane>`); one that fails a check stays
  `done` with the reason as its note
- removes the worktree of a lane whose `host=` is now another host, when it is clean and its branch is on
  `origin`; else `lanex: <worktree> is left: <why>` on stderr
- runs the beat's check for this host (`lost <lane>`)
- removes reservations whose `until=` is past

None of these changes the command's exit code.

## Reporting

### `lanex ask "<question>" [--lane <lane>]`

For a question asked without the dialog. Sets `waiting`, `question=`, `asked=`. Prints nothing. Without a text:
exit 2.

### `lanex hook start|ask|prompt|turn-end|end`

Called by the session program's hooks (`hooks.md`) with the event's JSON on stdin. **Always exits 0 and prints
nothing** (the one exception: `turn-end` at the budget), within 2 seconds, whatever happens: no lane, no board,
no network, bad input. A write it could not send goes to `$LANEX_HOME/pending`. It writes only on a change.

| Event | Effect on the lane found |
|---|---|
| `start` | the lane's `session=` is not this session: `session=`, `host=`, `boot=`, `pid=` set, `started=` removed, state `running` (from `queued`, `stopped`, `lost`, `idle` or `running`; `waiting` and `paused` keep their state and get the session). Else nothing |
| `ask` | `waiting`, `question=` the dialog's questions joined by ` / `, `asked=` now |
| `prompt` | `waiting` or `idle` becomes `running`; `question=`, `asked=` removed. Other states: nothing |
| `turn-end` | `running` becomes `idle`. `spent=` is set from the cost kept for the session (`hooks.md`) when it differs from the stored one by 0.50 or more. `spent` at or over `budget`, and no question open: `waiting` with `question=budget of <budget> reached: go on?`, and the answer of `hooks.md` "At the budget" on stdout |
| `end` | the input's `reason` is `clear`: nothing. Else any state but `stopped`, `done`, `queued` becomes `stopped` with `note=session ended` |

A lane found only by its folder, whose `session=` is another live session's, is left alone by all but `start`.

### `lanex spent <lane> <usd>`

Sets `spent=`. Prints nothing. Not an amount: exit 2.

### `lanex beat`

This host's check (`format.md`, "The beat"): writes `lost` for each of its lanes found gone, then pushes
`refs/beats/<host>`. Prints nothing. The primary out of reach: exit 3 (the timer's next run tries again). The
timer's units are `template/lanex-beat.{service,timer}` (every two minutes). A lane shown lost by another host's
beat reads, in WHAT, `not in <host>'s beat`. Every writing command runs the same check for its host first, on the
primary's board as fetched (not under a hook's deadline).

### `lanex report [--day <date>|--since <date>] [--json]`

From `closed/`, the live lanes and the journal; by default today (UTC). One line per lane that was alive in the
window, then the totals:

```
LANE    MODEL   RUNNING  WAITING  HELD            SPENT  END
pxe     opus    3h12m    25m      host-b 3h40m    6.40   done
layout  sonnet  40m      1h05m    -               0.90   -

2026-12-07   opus 6.40   sonnet 0.90   total 7.30
```

`RUNNING` and `WAITING` are the time in those states, `HELD` each thing with the time it was held, `END` the
last state of a closed lane or `-`. With `--since`, one totals line per day.

## Things changing hands

### `lanex lend <thing> --to <lane> [--until <time>]`

By the holder's lane (or the owner, with `--lane`). One commit: the claim becomes `lane=<borrower>`,
`lender=<holder>`, `since=` now, `until=`; the lender becomes `paused` with the note `lent <thing> to <lane>`.
Prints nothing. Not held by the caller: exit 1, the holder's line as `claim` prints it. Already lent: exit 1,
`lanex: <thing> is lent by <lender>; return it first`. `--until` takes a time (RFC 3339) or `HH:MM` (the next
one, local time).

### `lanex return <thing>`

By the borrower (or anyone, as `release`). Runs the lender's repo's `.lanex/epilog <worktree> <thing>` when
there, then one commit: the claim is the lender's again (`lender=`, `until=` removed, `since=` now), and the
lender becomes `idle` when its session is alive, else `queued` (not held). Prints nothing. Not lent: exit 1,
`lanex: <thing> is not lent`. An `until=` that is past shows on the board as `overdue` in the borrower's WHAT;
nothing is taken back.

### `lanex pass <thing> --to <lane>`

The claim changes hands for good: `lane=<the other>`, `since=` now, one commit. Prints nothing. Refusals as
`lend`.

### `lanex reserve <thing> --for <lane|owner> [--from <time>] [--until <time>] [--why "<text>"]`, `lanex unreserve <id>`

`reserve` prints the new id (`r3`). While the reservation runs (from `from=`, or at once, to `until=`, or
`unreserve`) only its lane can claim the thing. A reservation that overlaps another of the same thing for
someone else: exit 1, `lanex: <thing> is reserved for <x> from <from> (<id>)`. A thing that is held can be
reserved: the holder keeps it and the board says `overdue` once the reservation has started. `unreserve` of an
unknown id: exit 2.

## The dispatcher

### `lanex next [--json]`

Every queued lane with its reason; first the ready ones in start order:

```
READY
docs      sonnet  nothing  host-a,host-b   /home/user/.local/state/lanex/messages/docs
console   fable   host-d   host-a          -

THE OWNER STARTS
panel     opus    owner    host-a

WAITING
pxe-2     (after pxe)
fw        (needs host-c: held by old)
later     (held)
```

`READY`: the lane, its model, the things it would claim, the hosts that could start it (they have the repo, a
free slot, `where=` is empty or names them: known for this host; for others taken from their beat and the
limits), and its first message's file when one was written (`-` else). A section with no lane is left out;
nothing queued prints nothing. Start order: `priority=` higher first, then the longest queued; with
`order=cheapest`, at equal priority `sonnet` before `opus` before `fable` before any other model. A lane that
cannot start never holds back one behind it; a thing reserved for a lane that is not ready is given to nobody
else inside `reserve_guard` of the reservation's start. `--json`: `{"ready": [{"lane", "model", "things": [],
"hosts": [], "message"}], "owner": [the same], "waiting": [{"lane", "reason"}]}`.

### `lanex tick`

For a timer on a host. When `tick.<host>` is not `on`: nothing, exit 0. Else the tidying, then `start` for each
lane of `next`'s `READY` that can start on this host, in order, until none is left. Never: a held lane, a lane
that needs `owner`, anything while the primary is out of reach (exit 3). Prints one line per start: `lanex:
started <lane>`.

### The starter

`$LANEX_HOME/starter` holds one command line; `start` runs it with four more arguments (the lane, the worktree,
the model, the first message's file) and waits at most 60 seconds for it to exit 0. What the command can be is
found by the plan's trial task and written here then.

## `lanex ui`

The board, live, in a terminal (it reads every 5 seconds): the lanes, the things, the questions. Keys on the
line under the cursor: enter `show`, `h` hold, `u` unhold, `s` start, `r` release, `l` lend, `t` return, `v`
reserve, `q` leave. Each shows the plain `lanex` command it would run and runs exactly that command, as a
process, after `y`. Nothing can be done only here. Without a terminal: exit 2.

## A plan's lines

`plan` and `finish` read a plan's tasks so:

```
### Task 3: <title>
Model: opus · Needs: any pool1 · After: Task 1 · Lane: pxe · Budget: 10
- [ ] **Step 1:** ...
```

- A task starts at a heading `### Task <n>: <title>` and ends at the next heading of that or a higher level
- `Model:`, `Needs:`, `After:`, `Lane:`, `Budget:` each on a line of its own or joined by ` · `; a value ends at
  the ` · ` or the line's end, and at an opening bracket (the reason in brackets is not part of the value)
- `After:` names tasks (`Task 1, Task 4`); by default the task before it in the same lane. `Lane:` by default
  the plan's one lane. `Needs:` by default `nothing`
- A task is **done** when it has step boxes and every one is `- [x]`
- A lane's next task is its first that is not done; it waits (`after=`) for each `After:` task of another lane,
  as `<plan's slug>#<n>`, until that task is done in the plan on `main`

## A release

How a version of `lanex` is published; the launcher `bin/lanex-launch` runs what `version` names, checked against
`checksums`.

1. `./test` passes on `main`; `version` holds the number (`0.1.0`), `checksums` is empty or the last release's.
2. Tag and push the tag over git: `git tag v$(cat version) && git push origin v$(cat version)`. `gh` need not be
   logged in: the workflow `release.yml` on GitHub builds `lanex-linux-amd64` and `lanex-linux-arm64`
   (`CGO_ENABLED=0`) and attaches them to the release page, with their sums.
3. Wait for the workflow (Actions tab of the repo, or `git ls-remote --tags origin`; the release page
   `https://github.com/<owner>/<repo>/releases/tag/v<version>`).
4. Fetch the two files, `sha256sum` them, write `<sha256>  lanex-linux-<arch>` per line into `checksums`
   (they must equal the sums on the release page), commit and merge. Until that commit is on `main` the launcher
   exits 3 for the new version: it never runs an unchecked file.
5. A fix is a new version: raise `version`, tag again. Never move a tag.
