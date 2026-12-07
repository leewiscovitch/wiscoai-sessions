# `lanex` as a tool: a binary, the board in git, a queue and a dispatcher (design)

2026-12-07, worked out with the owner in lane `lanex-design` (model fable). Design and plan only: nothing built,
today's `bin/lanex` unchanged. The brief was the adopting lab's roadmap row for this tool and a day of real lanes
(its lanes plan, the status notes of the first-lanes task).

## Why

`bin/lanex` is 500 lines of bash over plain files on one host. A day of five to seven lanes showed what it lacks:

- The board's columns overflow: a long task pushes everything off the screen
- A lane's life is several commands in several places: `open`, a first message typed into a new session, `state`
  remembered by the session, `merge`, `close` from outside. The owner's own pastes of `open` never ran
- States and questions are seen only by asking. After a power cut every lane still reads `running`; a question
  asked in a session's window never reaches the board; a session the owner answered stays `waiting`
- Lending a held host works by hand (stop, release, someone else claims, the lane resumes) with no hand-over of
  the claim, nothing that keeps the host for the paused lane, no state that says so
- The board lives on one host. A session on another host cannot claim; when the main host is down nobody can
- Queued work is a note the coordinator reads; `lanex` checks no condition
- A lane's end reaches the coordinator by a message that waits on a permission prompt

The owner saw the likeness to a batch scheduler ("this is starting to remind me of sharing a cluster"): lanes are
jobs, the board is the queue's listing, pools are partitions. He chose **borrowing its ideas first**; running lanes
as real scheduler jobs is a later learning trial, not this design. Where it leads: a **dispatcher** that hands
ready plan tasks to whatever is free.

## Goals

- The board reads true without anyone asking: state, question, alive or lost, and why a queued lane waits
- A lane's whole life is `lanex` commands, each step one command, usable by a session, a hook, the owner
- The board and the claims are reachable from every host that runs sessions, and survive the main host being down
- A held thing can be lent and comes back; a thing can be kept for a lane or for the owner for a window
- Ready work is listed, then started, inside limits the owner sets; work that needs the owner queues on the owner
- Still small enough to read: one binary, one state repo whose files a human can read and mend with an editor

## Not goals

- Running lanes on a real batch scheduler (a later trial)
- The enforcing refusals of the lanes design's piece 2 (no end with uncommitted work, the "Never" lists): the
  hooks added here are where they attach, their rules are a design of their own
- A daemon that must be up for `lanex` to work. A timer that runs `lanex` now and then is allowed
- Limits per hot file, priorities by fair share, estimates of how long a task runs
- A web page for the board

## What would make it a failure

- A claim given twice, or a claim freed by a timer while its lane still used the thing
- A board that is wrong because a session forgot something (state must come from hooks, not from memory)
- A session started without the owner's release of its lane or plan
- Machinery the owner cannot read: a store only the binary can open, a state only the TUI can change
- A tool so tied to its language that leaving the language means starting again

## Decisions

The owner's, 2026-12-07:

1. **Git is the store.** A state repo holds the board; a claim is a pushed commit and a refused push means "try
   again against what is there now". No service. (Against: a small replicated service; a main host with a backup
   over SSH.)
2. **Go, kept easy to leave.** One static binary; every action a plain command; the TUI one subcommand. The
   owner: "start with Go, but keep in mind we might want to pivot later; don't make it so Go-centric that porting
   is hard". So the contract is written down apart from the code (below, "Kept portable"). (Against: Rust, Python
   with a TUI library, staying in bash.)
3. **The dispatcher starts released work only.** A queued lane is born held. The owner releases a lane or a plan
   once; from then its tasks start by themselves when ready, inside limits. Built in two steps: listing first
   (`lanex next`), starting later (`lanex tick`). A task that needs the owner never starts by itself.
4. The design as played back in the chat (the sections below), approved as a whole.

Everything else below is the session's call unless marked.

## Approaches

For the store, the one choice the rest hangs on:

1. **A git repo, compare-and-swap by push** (chosen). Every host with a clone and a key reads and writes; two
   remotes cover the main host or the hosting service being away; the history is the accounting; a human reads and
   mends it with git. A write takes a second or two; liveness needs something other than a commit per heartbeat
2. **A small replicated service** (three hosts, a leader). Fast, leases built in. Ports, authentication, a daemon
   to keep alive, far more to read
3. **Files on a main host, a backup over SSH.** Closest to today. The take-over is by hand and both can believe
   they are the main one

## The design

### The board repo

One git repo per owner (private: it names hosts and tasks), cloned by `lanex` into
`${LANEX_HOME:-$HOME/.local/state/lanex}/board` on every host that runs sessions. Plain `key=value` files, one
value per line, UTF-8, no quoting; a value never holds a newline.

```
format              the format's version, one number
things              <thing> <pool>...            one line each, no comments (as today)
primary             the name of the remote that takes writes (below, "Remotes")
limits              slots.<host>=<n>  tick.<host>=on|off  day_budget=<usd>  lane_budget=<usd>
                    lanes_per_repo=<n>  reserve_guard=<duration>  order=age|cheapest
claims/<thing>      lane= for= since= host=  [lender= until=]
lanes/<lane>        repo= task= model= needs= state= note= since=
                    [plan= task_id= after= hold= priority= budget= spent= array=]
                    [where= session= host= boot= pid= pushed= question= asked=]
reservations/<id>   thing= for= from= until= why=
closed/<date>-<lane>   a closed lane's last record, plus ended= and what it held and for how long
```

- `repo=` is a name, not a path: `lanes/<lane>` must mean the same on every host. Each host maps names to main
  checkouts in a local file outside the board, `$LANEX_HOME/repos` (`<name> <path>`); the worktree is always
  `<path>-<lane>`. A lane whose repo a host does not have is listed there, and cannot be started there. A path
  given where a name is wanted (`open --repo <path>`, as today) is taken: its last part is the name, and the map
  gets the line when it is new
- **A write** is: fetch, check the condition against what was fetched, commit, push. A refused push (someone else
  wrote first) resets to the remote and runs the whole step again, a few times, then exits 3. No lock, no
  check-then-write across hosts: the push is the atomic step. A claim's condition is "the file does not exist"
- One commit per command, its subject machine-readable: `<verb> <lane> [<thing>]` (`claim pxe host-b`), so
  `git log` is the journal
- **Remotes**, named, in `$LANEX_HOME/remotes` (`<name> <URL>` per line). **One of them is the primary** (the
  board's file `primary` names it): every write goes to the primary, or is refused. After a write the others are
  pushed too (a failure there is a warning; the next write heals it). The second is meant to be a bare repo on
  another host of the owner's, reached over SSH
- **The primary out of reach:** reads fall back by themselves to another remote, or to the last fetched copy,
  under one line `board as of <time>: primary not reachable`; writes are refused, exit 3. Never a claim against
  a copy. So a claim is never given twice, at the price that writing through an outage needs the owner
- **Changing the primary** is the owner's one command, `lanex primary <name>`: a commit that rewrites `primary`,
  pushed to the new primary. A host that cannot reach its primary looks at the other remotes; one whose `primary`
  names itself, in a commit newer than what the host knew, is followed. A host that still reaches only the old
  one would go on writing there: that needs both an outage and the owner's switch during it. `lanex doctor`
  compares the remotes afterwards: changes to different files are merged; a thing claimed on both sides is
  printed for the owner, both holders named, and nothing is decided for him
- Fetches are bounded (a few seconds); every git call runs under a timeout

### States

| State | Meaning | Set by |
|---|---|---|
| `queued` | no session; waits for its reason to clear (`open` is read as its old name) | `queue`, `plan`, `finish` when the lane has a next task |
| `running` | a session is working | the session-start hook; the owner's answer |
| `waiting` | the session asked the owner; `question=` holds the text | the question hook, `lanex ask` |
| `idle` | the turn ended and nothing was asked | the turn-end hook |
| `paused` | its thing is lent; it gets it back | `lend` |
| `stopped` | the session ended on purpose, work is left; the note says where | `lanex state ... stopped` |
| `lost` | the session is gone and said nothing (a crash, a power cut) | the beat, or any `lanex` on that host |
| `done` | merged, claims released; the worktree is removed by the next `lanex` outside it | `finish` |

A queued lane's **reason** is worked out when the board is printed, never stored, in this order: `held`,
`after <x>` (`after=` holds lanes, each waited for until `done` or closed, and plan tasks as `<plan>#<n>`, each
waited for until ticked in the plan on `main`), `needs <thing> (held by <lane>)`, `needs
<thing> (reserved for <x> from <t>)`, `no slot on <host>`, `budget (day)`, `ready`, and for a lane that needs `owner`: `ready (the owner starts it)`.

`lanex state` stays for the states a session sets itself (`stopped`, `waiting`, `running`); it keeps today's
arguments and exit codes.

### The board

`lanex` alone, fitted to the terminal's width (80 when there is none): fixed columns sized to their content with a
cap each, the last column takes the rest and is cut with `…`. Age, not a date.

```
LANE     STATE    AGE  MODEL   HOLDS   WHAT
pxe      running  2h   opus    host-b  Task 4: installs end to end
layout   waiting  12m  sonnet  -       ? wipe host-c?
console  queued   1h   fable   -       (needs host-d: held by owner) serial over the wire
docs     queued   5m   sonnet  -       (held) plan docs, Task 2
old      lost     3h   opus    host-a  host-a silent since 14:02
owner    held     1d   -       host-d  trying the panel keys

questions: layout (12m): wipe host-c?
free: host-e, camera     reserved: host-d for console from 18:00
```

- WHAT: a waiting lane shows `? <question>`; a queued one its reason in brackets, then the task; a lost one why;
  otherwise the note, else the task
- `questions:` lists every open question, oldest first: the one place the owner's open questions are. It is also
  how a lane's end reaches a coordinator: it reads the board, no message needed
- `lanex --wide` cuts nothing; `lanex --json` is the same data for programs; `lanex show <lane>` as today, plus
  the session, its host, the question, the reason, what was spent
- Running lanes first, then waiting, idle, paused, stopped, lost, queued (in start order), done

### A lane's life

| Step | Command | What it does |
|---|---|---|
| queue | `lanex queue <lane> --repo <name> --task "<text>" [--model] [--needs] [--after <lane>,...] [--budget <usd>] [--priority <n>]` | the record only, `queued`, `hold=1`. No worktree yet |
| queue a plan | `lanex plan <file> [--repo <name>]` | one lane per `Lane:` name in the plan (default: the plan's slug), its next task the first unticked one; held |
| release | `lanex unhold <lane>\|--plan <file>`, `lanex hold <lane>` | clears or sets `hold=` |
| start | `lanex start <lane> [--print]` | **prolog:** refuse unless the reason is `ready` (or `--force` by the owner); one commit first puts `host=` (this host) and `running` with "starting" on the lane, so two hosts never start one lane; make the worktree (today's `open`, with `.lanex/open`; from `origin/<lane>` when that exists; one that is there from the lane's earlier task is used as it is); claim what `needs=` names (`any <pool>` becomes a name); run the repo's `.lanex/prolog <worktree> <things...>` if there is one; write the first message; start the session through the starter (below) |
| report | hooks (below), `lanex ask "<question>"`, `lanex state` | the board follows the session |
| finish | `lanex finish [<lane>] [--stop "<note>"]` | **epilog:** today's `merge`, retried by itself while `main` moved and nothing conflicts (a conflict stops it, as today); the repo's `.lanex/epilog <worktree> <things...>` (the host back on `main`); release the lane's claims (a lent one goes back to its lender); then `done`, or `queued` for the plan's next task of this lane. `--stop`: no merge needed, the branch pushed (`pushed=` its commit), claims released, `stopped` |
| close | by itself | any `lanex` write run on the lane's host outside a `done` lane's worktree removes it with today's `close` checks; a lane that fails one stays `done` with the reason in its note. `lanex close` stays for doing it by hand |

`open`, `merge`, `close`, `claim`, `release`, `list`, `show`, `log`, `state` keep their arguments, output and exit
codes: the rule files name them and sessions use them. `open` is `queue` and the worktree in one, not held.

**A lane and its hosts.** The record is on the board; the worktree and the branch are on the host that started
it (`host=`). A lane lives through all its tasks: its worktree and branch stay between a `finish` and the next
`start`, and are removed only when the lane is `done`, by its host, which then moves the record to `closed/`. A
lane moves to another host only through its pushed branch: `state stopped` and `finish --stop` push it, the next
`start` elsewhere begins from `origin/<lane>`, and the old host removes its own worktree when it next sees the
lane is not its own (clean and pushed, else it says so and leaves it). A lost lane on a dead host has only what
was pushed: `show` says which commit. `where=<host>` binds a lane to one host; without it any host that has the
repo may start it.

**Who is the owner, to the binary: nobody.** As today, every caller is trusted and names its lane (`--lane`,
`$LANEX_LANE`, the folder); the owner's lane is `owner`. "By the owner" in this design is a rule for sessions,
kept by the rule files, and every write's commit names the host and the lane that made it, so the journal shows
who did what. Marking the owner's calls by a key is left out until a session is seen to break the rule.

**The first message** is written by `lanex start` from a template in the repo (`.lanex/first-message`, else the
built-in one): the lane, its worktree, what to read, the task (from the plan when `plan=` is set), what it holds,
whom it reports to (the board), how it ends (`lanex finish`). It is the message that worked on the first day,
made once instead of typed each time.

**The starter.** How a program starts a session that the owner then sees among his sessions is not known; today
only a session can (a tool of its own). So it is a seam: `lanex start --print` writes the message and the place
and starts nothing (a coordinator session passes it on, as today), and a host may name a starter command in
`$LANEX_HOME/starter` that gets the lane, the worktree, the model and the message's file. The plan's trial task
finds out what such a command can be. A start is counted only when the session-start hook has reported in; a
lane with no session two minutes after its start reads `lost` with "never started".

### The session reports itself

`lanex hook <event>` is called by the session program's hooks, reads the event from stdin and finds the lane from
the folder. In a folder that is no lane's worktree it does nothing and exits 0; it never blocks a session because
the board is out of reach (it notes the write in `$LANEX_HOME/pending`, with the state it started from, and the
next `lanex` sends it; a pending write whose lane is no longer in that state, or no longer on this host, is
dropped).

| Event | Effect |
|---|---|
| a session starts | `session=`, `host=`, `boot=` (the host's boot id), `pid=`; state `running` |
| the question dialog is about to open | state `waiting`, `question=` its text, `asked=` now |
| the owner sends a message | `waiting` or `idle` becomes `running`, the question cleared |
| a turn ends | `running` becomes `idle`; `spent=` updated when it moved by a set step; at the budget, see below |
| the session ends | anything but `stopped`, `done`, `queued` becomes `stopped` with "session ended" |

A hook writes only on a change, so a busy session makes a few commits, not one per tool call. Which events the
session program offers, and what each one's input holds (the session's id, the question's text, the cost so far),
is read from its documentation in the plan's first task, not assumed here; an event that is missing leaves its
row to the session (`lanex ask`, `lanex state`).

### Alive or not

- At its start a session's lane records the host, the host's boot id and the session's process
- `lanex beat`, from a timer on every host that runs sessions (every two minutes): for each lane whose session is
  on this host, is the boot id the same and the process there? It then pushes **one ref**, `refs/beats/<host>`,
  holding the time and the lanes found alive. A ref, not a commit on the branch: no history grows
- A lane found gone is written `lost` by that same run (one commit), so after a power cut the first beat of each
  host turns its lanes `lost`: the board is right again within minutes of the host being back
- Seen from another host: the beat is fresh and names the lane, alive; fresh and does not, `lost`; older than
  three beats, the board shows `host silent since <t>` beside the lane's stored state
- **A claim is still never freed by itself.** A lost lane holds what it held; the board says so. The owner, or a
  session that picks the lane up, releases or keeps it
- Without the timer everything still works: any `lanex` run on a host does that host's check

### Lending, passing, reserving

- `lanex lend <thing> --to <lane> [--until <time>]`, by the holder's lane or the owner: one commit rewrites the
  claim (`lane=<borrower>`, `lender=<holder>`, `until=`) and sets the lender `paused` with "lent <thing> to
  <lane>". One commit: no third lane can take the thing in between
- `lanex return <thing>` (and `release` on a lent thing): runs the repo's epilog for that thing, then one commit
  gives the claim back to the lender and sets it `queued` (reason `ready`) or, when its session is still there,
  `idle`. `until=` is shown on the board and overdue is said; nothing is taken back by force
- `lanex pass <thing> --to <lane>`: the claim changes hands for good, one commit
- `lanex reserve <thing> --for <lane|owner> [--from <time>] [--until <time>] [--why "<text>"]`, `lanex unreserve
  <id>`: while a reservation runs, only its lane can claim the thing. Before it starts anyone can claim, and is
  told `reserved for <x> from <t>`; the dispatcher gives the thing to nobody else inside `reserve_guard` of the
  start. A claim that runs into a reservation is shown as overdue, never ended

### The owner as a thing

`owner` is a thing in `things`, a pool of one. A task whose `Needs:` names it (his hands or eyes for a stretch)
claims it like a host, so one such lane runs at a time and the rest read `needs owner (held by <lane>)`. Such a
lane is never started by the dispatcher: free, it reads `ready (the owner starts it)`, and he, or a coordinator
on his word, runs `lanex start`. A reservation on `owner`
by the owner himself says when he is away or busy ("until 18:00"); work that does not need him fills that time.
A question (`waiting`) does not claim the owner: questions queue on the board in the order asked.

### Budget and the report

- `budget=` on a lane (default `lane_budget`), in the list-price measure the sessions' records already carry. It
  measures how much of the shared usage a lane took, not money
- The turn-end hook keeps `spent=`. At the budget it sets `waiting` with the question "budget of <n> reached:
  go on?" and tells the session to stop and ask. Where a hook reads the cost is found in the plan's first task;
  if it cannot, `lanex spent <lane> <usd>` is called by whoever can read the session's record
- `lanex report [--day <date>|--since <date>]`: per lane the model, the things held and for how long, the time
  in each state, what was spent; totals per day and per model. From `closed/` and the live lanes, with the
  journal for the times

### Plans as job specs

`lanex plan <file>` reads a plan as the rules already ask it to be written, plus three optional lines:

```
### Task 3: <title>
Model: opus
Needs: any pool1
After: Task 1            (default: the task before it in the same lane)
Lane: pxe                (default: one lane for the whole plan, named by the plan's slug)
Budget: 10
```

A ticked task (every step `[x]`) is done. A lane's next task is its first unticked one whose `After:` tasks are
done; its model and needs become the lane's for that start. Tasks with different `Lane:` names run side by side.
`finish` reads the plan again from `main` and queues the lane's next task or ends the lane.

### Arrays

`lanex queue <lane> --each <pool>|<a>,<b>,...` makes one lane per thing (`<lane>-<thing>`, each needing its
thing, `array=<lane>`); the board folds them into one row (`3/4 done`) that `lanex show <lane>` opens. Each part
is a lane of its own with its own worktree and merge. Last in the plan; nothing else depends on it.

### The dispatcher

- **`lanex next`** (first): every queued lane with its reason; the `ready` ones in start order, each with the
  thing it would claim, the host it would run on and its first message's path. Start order: `priority` (higher
  first), then age, or cheapest model first when `order=cheapest`. A lane that cannot start never holds back one
  behind it; only `reserve_guard` keeps a thing free for a lane that is not ready yet
- **Limits**, all in `limits`, all checked by `next`: session slots per host, lanes per repo (merges collide),
  the day's budget (the sum of today's `spent`), the lane's own budget
- **`lanex tick`** (later, after `next` has been used by hand for some days): closes `done` lanes, marks lost
  ones, then starts each `ready` lane whose `hold=` is cleared, through the starter, until a limit stops it. **It
  starts only on its own host:** a timer on every host whose `tick.<host>` is `on` runs it, and each takes the
  lanes that fit it (it has the repo, a free slot, `where=` is empty or names it). `start`'s first commit is what
  keeps two hosts off one lane, so there is no leader to elect or move, and a host that is down simply starts
  nothing. `next` names, for each ready lane, the hosts that could take it
- **Never by itself:** a held lane; a lane that needs `owner`; anything while the primary is out of reach

### The TUI

`lanex ui`: the board, live (it fetches every few seconds), for the owner in a terminal. A list of lanes, a list
of things, the questions; a key opens a lane's `show`. Keys for `hold`, `unhold`, `start`, `lend`, `return`,
`release`, `reserve`; each shows the plain command it will run before it runs it, and runs exactly that. Nothing
can be done only here. It is the one part that uses a library of the language.

### Kept portable

- **The contract is two documents**, written before the code: `docs/lanex/format.md` (the board repo's files, the
  write step, the journal's subjects, the beat ref) and `docs/lanex/commands.md` (every command, its arguments,
  output and exit codes). The code follows them; a change to behaviour changes them first
- **The behaviour tests are shell tests** (`tests/*_test.sh`, as today) that run whatever `lanex` is on the path
  against throw-away git repos. Another implementation passes them or is not `lanex`. Go's own tests cover only
  what is inside (parsing, the width fitting)
- **git by its command**, not a library: what the binary does can be done by hand, and a port calls the same
  commands. The standard library for everything else; the TUI's library only in the `ui` package
- Today's script stays in the repo as `bin/lanex-bash` until the switch is done, and is the reference for the
  nine old commands. Today's three test files are kept in what they assert about those commands (arguments,
  messages, exit codes, what is refused); their setup changes (a helper makes a board with a bare repo beside it
  as the primary, and reads lanes and claims from it), and the assertions on the old board's columns are
  replaced by the new board's

### Shipping it

- The source is in this repo (`cmd/lanex`, `internal/`). The repo has no CI today: a workflow of the hosting
  service is added that runs `./test` and, on a version tag, builds a release on the repo for the platforms the
  hosts are (64-bit x86 and ARM at least), with checksums. The repo is public, so the launcher fetches without a
  key
- `bin/lanex` becomes a short bash launcher: it runs `$LANEX_HOME/bin/lanex-<version>`, the version named in a
  file of the clone; when that file is missing it fetches the release, checks it against the checksum committed
  in the clone, and runs it. Hosts keep following `main`: a pull brings the new version's number, the first call
  brings its binary. No toolchain on the hosts. Without the network the last binary keeps running, and says so
- `./test` builds the binary from the source when a Go toolchain is there (the host that develops it, CI), else
  it tests the released one

### Moving over

`lanex migrate` reads today's `$LANEX_HOME` (`things`, `claims/`, `lanes/`) into a board repo, once, on the main
host; `open` becomes `queued`. Until a host's sessions use the new binary they keep the old script and the old
files; the switch is one moment for all hosts of an owner (two stores would both give claims), done with no lane
running. The rule file `lanes.md` and the hand-over start's rule then name the new commands (`finish`, `start`),
inside their word limits. The adopting project's side is its own: the board repo and its keys, the second
remote, the hooks in the hosts' settings, the timer, the things and limits.

## The order of the build

One plan, three parts; the switch from today's script falls at the end of the first.

1. **To the switch:** the contract's two documents; the binary with the nine old commands on the git store; the
   new board; the hooks; the beat; `migrate`; the release and the launcher; the switch
2. **The queue:** `queue`, `hold`, `unhold`, the reasons, `start` and `finish` with prolog and epilog; the TUI;
   `lend`, `return`, `pass`, `reserve`; `owner`; the budget; `report`; `next`
3. **The dispatcher:** `plan`; the starter's trial; `tick`; arrays

## Calls made here, not the owner's words

- **Writes only to the primary, the primary changed by the owner's command:** no claim given twice, at the price
  that an outage of the primary stops writes until he switches (reads go on by themselves)
- A lane moves between hosts by its pushed branch; every host ticks for itself, no leader
- Every caller trusted, as today; the journal names who wrote
- A lane that needs `owner` is always started by hand

- The state repo's layout, `repo=` as a name with a local map, the write step, the remotes' order, `doctor`
- The states' names and the reasons' order; `open` kept as `queued`'s old name; the old commands unchanged
- The board's columns; age instead of a date
- Hooks as the way a session reports; a hook never blocks on the board
- The beat as a ref, every two minutes, a timer rather than a daemon; `lost` written, claims kept
- `lend` / `return` / `pass` / `reserve` and their one-commit rule; reservations never end a claim
- `owner` as a thing; questions do not claim him
- The budget's measure and what happens at it
- The plan lines `After:`, `Lane:`, `Budget:`; one lane per plan unless it says otherwise
- Start order by priority then age; limits in one file; the dispatcher moved by hand
- The launcher and releases; git by its command; the contract's two documents
- Today's script kept as the reference until the switch

## Left to the builder

- The Go packages' cut, the argument parser, the TUI's layout in detail
- The caps of the board's columns, the retry counts and timeouts (start from: 5 tries, 5 s a fetch)
- The exact text of messages; the built-in first message's wording (from the one used on the first day)
- The journal subjects' full list, fixed in `format.md` as the first task writes it
- How `closed/` records the time held per thing (from the journal, or kept as it goes)

## What comes after

- The real-scheduler trial (the owner's choice: later)
- Piece 2's refusals, attached to `lanex hook`
- Sessions on a target host's own toolbox: they need this design's board off the main host and nothing more of it
- A fair share between repos or models, once the report shows it is needed
