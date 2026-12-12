# Chains with gates: work that runs on without the owner's yes in between (design)

2026-12-10, lane `chains` (model fable), opened by the coordinator on the owner's yes ("Approve as is"). Design and
plan only: nothing is built here. Approved by the owner on 2026-12-10 ("approved!"). The plan is `docs/superpowers/plans/2026-12-10-chains.md`.

This repo holds no value of any lab: "the main host" is where the coordinator and most lanes run, "the session
program" is the program a session runs in, examples are neutral.

## Why

Today every task of a plan ends with a hand-over and waits for the owner to start the next. For work with a
clear path that is a wait for nothing. The owner:

> "what can we do to reliably queue up jobs that can run without my acknowledgement. I would want to use this
> when there is a clear path, not many unknowns, and if it does hit an issue stops/logs/waits. I think in my
> mind having built in end goals can help? like we have one task, which has three segments. if segment 1 ends
> as expected (or within a range), then it goes on to the next. if that one comes up with a different than
> expected answer, it stops...otherwise goes on to the third/last one."

He sees the likeness to a batch scheduler and likes it ("this is getting more and more like slurm...I like
it!"), asked whether the session program still drives and judges on the way when a scheduler orders the work
(yes: below, "Judged checks"), and set the order: "keep that slurm goal as the next phase, but lets get this
working without it first".

## Goals

- A run of tasks is approved once, up front, and then runs segment after segment with no yes in between
- Each segment ends on an outcome stated before the run and checked by a program, not by the session's opinion
- Anything unexpected stops the run where it is: the lane waits with the check and the value seen, a log entry
  says what happened, the owner hears of it once, and nothing after it starts
- Where the owner allowed judgement beforehand, the session may use it, inside a stated bound, and every use is
  on record with its reason
- The chain is written once and runs under any engine: one session today, a runner on the main host next, a
  real batch scheduler later, with no rewrite

## Not goals

- A real batch scheduler as the engine (the next phase: its section below records the mapping and what is open)
- Branches ("on this value do that instead"), loops, a check rerun by itself
- Work with unknowns: a chain is for a clear path; design, puzzling failures and anything that needs the owner's
  eyes stay tasks with a hand-over
- Enforcing by a hook what a session may run (the lanes design's piece 2; named where it would attach)
- The Go `lanex`'s queue and `tick`: they are the lanex plan's; this design says what they take over

## What would make it a failure

- A segment starting after a miss, or after the chain's text changed since the owner approved it
- A session passing its own gate: by deciding a value is "close enough" outside a stated bound, or by editing a
  check
- An irreversible step run that the owner never saw by its exact command
- A stop nobody hears of
- A chain that must be rewritten to move to another engine

## Constraints found

- **Starting a session from a session always asks the owner** and cannot be approved in advance (the coord-fix
  design, part D). So no session can hand a chain's next segment to a fresh session unattended
- **The queue is designed and not built.** The lanex plan has plan tasks as job specs (`Model:`, `Needs:`,
  `After:`, `Lane:`, `Budget:`), a plan released once, `start`, `finish` and `tick`; all behind its Task 9 (the
  switch to the Go `lanex`), still open. Today's `lanex` is the bash script
- **A session's cost cannot be read by a program yet** (the lanex plan, status notes of Task 1: no hook's input
  has it; Task 14 finds the way)
- **One model per session** (`models.md`), and the six imported rule files hold 1611 of 1625 words

## Decisions

The owner's:

1. Segments with stated end goals; a pass goes on, anything else stops, logs and waits (his words above)
2. Scheduler ideas, adapted to the human flow; a real scheduler is the next phase, after this works without it
3. The session program stays the driver of every segment and may judge on the way where allowed

Everything else below is this session's call until he approves this document; the ones most worth his eye are
listed at the end.

## Approaches

Where a chain lives and who decides a gate:

1. **A chain is a run of tasks in a plan, each with check lines; a program runs the checks** (chosen). A plan's
   task already carries what a job needs (model, needs, order, budget) and `lanex plan` is designed to read
   it; a chain adds an outcome and a limit to the task and one line to the plan. The session does the work, a
   small script decides pass or miss, so the result does not depend on the session's reading of its own work
2. **A chain file of its own** (a list of segments with commands and checks, apart from the plans). Easier to
   parse; but it says a second time what the task says, the two drift, and the queue the lanex plan builds
   would need a second reader
3. **Outcomes in prose, judged by the session.** Nothing to build; but a session is a poor judge of its own
   work, and "reliably" was the owner's first word

For what runs it, the engines below: one format, several runners, built in order.

## The chain

### A segment is a task

A segment is one task of a plan, as the rules already ask it to be written, with these lines added. Each stands
on a line of its own (a command may hold anything, so it is never joined to another line by ` · `); `Limit:`
may be joined like `Model:`.

```
### Task 2: copy the archive
Model: sonnet · Needs: any pool1 · Limit: 45m
Start: `test -d /srv/new` exit 0
Expect: `diff -rq /srv/old /srv/new` exit 0
Judge size: `du -s --block-size=G /srv/new | cut -f1` in 90G..120G, up to 150G
- [ ] **Step 1:** ...

### Task 3: remove the old copy
Model: sonnet · Needs: any pool1 · Limit: 10m
Allowed: `rm -rf /srv/old`
Expect: `test -e /srv/old` exit 1
Expect: `du -s --block-size=G /srv/new | cut -f1` = {2.size}
```

| Line | Meaning |
|---|---|
| `Start: <check>` | must hold before the segment begins; a miss stops the chain with nothing done |
| `Expect: <check>` | must hold when the segment ends; a miss stops the chain. No judgement |
| `Judge: <check>, up to <b>` | as `Expect:`; a value outside the expected range and inside the outer bound may be accepted by the session, with a written reason. Outside the bound: a miss |
| `Limit: <duration>` | the segment's working time (`45m`, `2h`): from its begin to its end; after a stop, from the owner's `answer` anew, so time spent waiting for him never counts. Over it: a miss |
| `Allowed: <command>` | an irreversible command the owner approves with the chain, by its exact text |
| `Ask: <question>` | the chain holds before this segment until the owner has answered |
| `Not before: <time>` | the segment does not begin earlier (`22:00` in the host's time zone, or an RFC 3339 time) |

A segment of a chain has at least one `Expect:` or `Judge:` line and a `Limit:`; a chain with a segment that has
neither is refused when it is shown or approved.

### A check

`` `<command>` <test> ``: the command in backticks (a backtick inside is not allowed: put it in a script of the
repo), run by `bash -c` in the lane's worktree, under a time limit of its own (60 seconds; `Start:`, `Expect:`
and `Judge:` take `, within <duration>` at the line's end for a slower one). **A check only reads**: it may be
run twice and changes nothing.

| Test | Holds when |
|---|---|
| `exit <n>` | the command's exit code is `<n>`; its output is not looked at |
| `= <text>` | exit 0 and the output equals `<text>` (both trimmed of spaces and newlines at the ends) |
| `in <a>..<b>` | exit 0 and the output is one number between `<a>` and `<b>`, both included. A unit letter or `%` after the number (`90G`) must be the same on the output and both ends; it is compared as text, not converted |
| `~ <regex>` | exit 0 and a line of the output matches the extended regular expression |

A command that ends by its time limit, or cannot be run, is a miss, whatever the test.

**A name.** `Expect size:` or `Judge size:` gives the check a name (`^[a-z][a-z0-9-]*$`); the value it saw is
kept. A later check's test (not its command) may hold `{size}` (this segment's) or `{2.size}` (Task 2's), put in
before the test is made. This is how a later expectation follows an earlier value without anyone rewriting it.

### Judged checks

The owner asked whether the session can still evaluate and go on when a value was expected wrongly. It can,
where the chain says so beforehand:

- `Judge:` takes the test `in <a>..<b>` and an outer bound: `, up to <c>`, `, down to <c>`, or both
- Inside `<a>..<b>`: a pass, as with `Expect:`
- Outside it and inside the bound: the checker passes it **only with a reason from the session** (below, `end
  --judged`). The session looks at what it saw, decides whether the rest of the chain still holds, and either
  gives its reason or stops the chain
- Outside the bound: a miss. No reason passes it
- **A session never changes a check, a bound or a later segment's lines.** The approval is of the text the owner
  saw (below); a later value that depends on this one is written with `{name}`; anything else that no longer
  fits is a stop for the owner. (The coordinator's first answer had the session adjust the following segment's
  expectations; that would be a session approving its own work.)
- Every judged pass is in the chain's history with the value and the reason, so the owner sees where judgement
  was used and can tighten or widen that check next time

### Steps that always stop

- **An irreversible step** (deleting data, an apply, a restart that cuts something, a write to a disk) runs in a
  chain only when its exact command stands on an `Allowed:` line of the segment in hand, so the owner saw it
  when he approved. The session's rule: about to run something irreversible that is not on such a line, it
  stops the chain ("needs the owner"), whatever the checks say. Good practice, shown in the summary when it is
  missing: an `Allowed:` segment has a `Start:` check that proves its precondition (the copy exists)
- **A step whose effect cannot be shown beforehand** cannot be approved beforehand: an apply of a plan that is
  made during the run, a delete whose list is worked out on the way. The chain ends before it, or holds there
  with `Ask:`; the owner then sees the real thing
- **The adopting project's own rules win.** A chain's approval never covers what the project says needs the
  owner each time
- This is a rule for the session, not a lock: the checker cannot see what a session runs. Where a lock would
  attach is the lanes design's piece 2 (a hook on the tool call), and for a headless run the fixed permissions
  of the job (below)

### The chain's line, and the approval

One line in the plan, before the chain's first task, names the chain:

```
Chain: archive · Tasks 2-4 · Cap: 15 · Notify: end
```

- `Tasks <a>-<b>`: tasks of one lane, in the plan's order. `Cap:` the whole chain's cost (an amount, as
  `Budget:`). `Notify: end` (the default) or `Notify: miss` (say nothing when all passed). A plan may hold
  several chains; a task is in at most one
- **The owner approves a chain once, from a summary** the checker prints (`show`): per segment its title,
  model, needs, limit, every check as written, every `Allowed:` command set apart, every `Ask:`; the cap; what
  is not enforced; and the chain's **fingerprint**. The session puts the summary to him as approve / edit /
  cancel
- **The fingerprint** is the SHA-256 (its first 12 characters shown) of the chain's line and its tasks' text,
  each from its heading to its end, with every step box read as `- [ ]` (ticking a step does not change it) and
  spaces at line ends dropped
- **`approve`** records, outside the worktree, the plan's path, the chain's name, the fingerprint, the time,
  the lane that recorded it and the owner's words, quoted. Every `begin` and `end` works the fingerprint out
  again from the worktree's plan and refuses when it differs (`the chain changed since it was approved`). An
  edit to an approved chain, however small, needs a new approval
- **The files a check calls are approved with it.** Every word of a check's or an `Allowed:` command that is the
  path of a file in the worktree (a script of the repo) is listed in the summary and its content goes into the
  fingerprint: a session cannot pass a gate by editing the script behind it. What a command reaches any other
  way (a program on the host, a file it names only at run time) is covered by the rule alone
- **Where.** The plan is on `main` and the chain's lane is open before a chain is approved. `show` reads any
  checkout (the coordinator shows the summary from the main checkout); `approve`, like every command here,
  takes `--lane <lane>` and records under that lane; `begin` and `end` read the plan in the lane's worktree,
  which holds the same text or the fingerprint differs. A chain runs on one host from its approval to its end:
  the record is that host's until the board carries it (engine 4)
- **An approved chain is changed only by a new approval.** `approve` on a lane whose chain is stopped (never
  while a segment is begun and not stopped) records the new fingerprint and the owner's new words. The record
  keeps a fingerprint per segment: a passed segment whose own text and files did not change keeps its pass and
  its named values; a changed one is open again. This is the way on when the stop's cause was the chain's own
  text (an expectation written wrongly)
- Every caller is trusted, as everywhere in `lanex`: the record guards against drift and against a session
  talking itself into a change, and makes a change visible; it is not a lock against a caller who lies about the
  owner's words. (Marking the owner's calls by a key is on the lanex plan's "not in this plan" list.)

### Verdicts

A segment ends in exactly one:

| Verdict | When | What follows |
|---|---|---|
| **pass** | every check held (a judged one with its reason), inside the limit | the next segment may begin; after the last, the chain is done |
| **miss** | a check did not hold, a command failed, the limit or the cap was passed, the chain's text or a fingerprinted file changed | the chain stops |
| **needs the owner** | the session stopped it: an irreversible step not allowed, something outside the plan, a judged value it will not accept, an `Ask:` | the chain stops |

**A stop** is always the same four things: the lane is set `waiting` with the check and the value seen (`lanex
state <lane> waiting "chain archive, Task 2: Expect `...` in 90G..120G, saw 164G"`); the history has the line;
the session writes a log entry (what ran, the history as a table, what is only on a host, what the owner is
asked) and commits and pushes it; one notification, from whoever stopped (the session in engines 1 and 2, the
runner in engine 3). Then the turn ends. The watch's own lines (`WAITING`, `OVER`) are the net under that, as
for every waiting lane, and are not held back for a chain's lane. `Notify:` is read by the same party: at the
chain's end it notifies once, or not at all with `Notify: miss`.

A `begin` for a segment whose predecessor has no pass is not a stop but a caller's mistake: exit 1, nothing
recorded, the lane's state untouched. An `Ask:` is a stop like any other, except that it was planned: it cannot
be answered when the chain is approved (its point is that the owner sees the real thing then), and a session
that can ask the owner asks in its own session and goes on at his answer.

**After a stop, only the owner moves the chain**, by his words recorded with `answer`:

- the cause was mended (by him, or by the session on his word): `answer`, then the segment's `end` (or, after a
  `Start:` miss, its `begin`) is run again, every check anew
- he accepts it as it is: `answer --accept` passes the segment as his (after a `Start:` miss: the precondition
  is taken as given and `begin` goes on), on record as his
- the chain's own text was wrong: it is edited, merged and approved anew (above)
- the chain is over: `cancel`; the rest stays as plain tasks with hand-overs

A check is never run again by itself, and a segment is never run again by itself: a session that finds a
segment begun and not ended (it died, its host restarted) reports that and stops.

### The history

One line per event, kept outside the worktree while the chain runs: the time, the task, the event (`begin`,
`check`, `judged`, `pass`, `miss`, `stop`, `answer`, `cancel`), the check as written, the value or exit code
seen, the verdict, the reason or the owner's words. `status --markdown` prints it as a table; the session puts
that table into the log entry at every stop and at the chain's end, so the record is in the repo. Cost per
segment joins it when the lanex plan's Task 14 can read it.

## The checker: `bin/lanex-chain`

A bash script beside `bin/lanex-watch`, as that one was built: usable with today's `lanex`, moved into the Go
`lanex` as `lanex chain ...` with the same words when the queue is there. It finds the lane as `lanex` does. Its
own files are in `$LANEX_HOME/chains/`: `<lane>` (a record: the plan's path, the chain, the fingerprint, the
approval, the segment in hand and when it began, each segment's verdict, the named values) and `<lane>.history`.

| Command | Does | Exit |
|---|---|---|
| `show <plan> [<chain>]` | prints the summary and the fingerprint; names what is wrong with the chain | 0; 2 a malformed chain |
| `approve <plan> [<chain>] --words "<the owner's words>"` | records the approval; on a stopped chain, the new one | 0; 1 a segment of this lane's chain is begun and not stopped, or the lane has another chain; 2 |
| `begin <n>` | the fingerprint, the segment before it passed, `Ask:` answered, `Not before:`, every `Start:` check; records the begin; sets the lane `running "chain <name> <i>/<k>: Task <n>, until <time>"` | 0; 1 a miss (the lane is set `waiting`); 4 not yet (`Not before:`; nothing recorded); 5 needs the owner (`Ask:`; the lane is set `waiting` with the question) |
| `end <n> [--judged <name> "<reason>"]...` | the fingerprint, the limit, every `Expect:` and `Judge:` check; records the verdict | 0 pass; 1 a miss (the lane is set `waiting`); 6 a judged value waits for a reason (nothing recorded but the values seen; the line says which check, the value, the range and the bound) |
| `stop "<reason>"` | the session's own "needs the owner": records it, sets the lane `waiting` | 0 |
| `answer <n> --words "<the owner's words>" [--accept]` | records the owner's answer: clears an `Ask:` or a stop so `begin` or `end` may run again; with `--accept`, passes the segment as his | 0; 1 nothing to answer |
| `cancel --words "<the owner's words>"` | ends the chain; the record goes to `chains/closed/` | 0 |
| `status [--markdown]` | where the chain stands, the history | 0; 1 no chain in this lane |
| `run <plan> [<chain>]` | engine 3: every segment in turn, each a headless run (below; built after its trial) | 0 the chain is done; 1 it stopped |

Usage errors are exit 2, its own state failing exit 3, messages one line on stderr starting `lanex-chain: `, as
`commands.md` says for `lanex`. `end` on the last segment with a pass prints `chain <name> done: <k> of <k>
passed, <j> judged` and moves the record to `chains/closed/<date>-<lane>-<chain>`. The clock is `$LANEX_NOW`
when set, so the tests need no waiting. Seams for the tests as in `lanex-watch`.

**`OVER`, a line of the watch.** A segment that hangs never reaches `end`, so its limit is never checked by the
checker. `bin/lanex-watch` gains `OVER <lane>: <minutes> min past its limit`, read from `chains/<lane>`, in
both of its modes, only while the lane is `running`: the coordinator, or the phone through the timer, hears of
it like a quiet lane.

## The engines

The chain, its checks and its approval are one thing; what runs the segments is another.

| | Engine | A segment is | Model | Built |
|---|---|---|---|---|
| 1 | **One session** | a stretch of one session's work | one for the whole chain | first |
| 2 | **A session with a subagent per segment** | a subagent, started by a thin session that only begins and reads verdicts | each segment's own | a trial |
| 3 | **The runner on the main host** | a headless run of the session program, started by `lanex-chain run` | each segment's own | after its trial |
| 4 | **`tick`** (the Go `lanex`) | a session the dispatcher starts | each segment's own | the lanex plan |
| 5 | **A batch scheduler** | a job | each segment's own | the next phase |

In every engine the session program does a segment's work and calls `end`; the engine only decides who starts
the next segment and sees `end`'s exit code.

### Engine 1: one session

Usable as soon as the checker is. A session (started by the coordinator or the owner, told "run chain
`<name>` of `<plan>`"; the approval is already recorded, or it shows the summary and asks first):

1. `lanex-chain status`: a chain begun and not ended is reported, never continued by itself
2. For each segment: claim what `Needs:` names (a held thing: `stop`, as `lanes.md` says); `begin <n>`; the
   task's steps, each ticked and committed; `end <n>`. Exit 6: decide, then `end --judged ...` or `stop`
3. A pass: `lanex merge` (a segment is a task: it ends merged), release what the next segment does not need,
   and go on to the next `begin`, without a closing message
4. A stop, or the chain's end: the log entry with the history's table, pushed; one notification; the closing
   message with its hand-over block (a stop asks the owner its one question instead)

Its limits: one model for all segments (`show` says when the segments' models differ: "needs engine 2 or 3");
the context grows with every segment, so chains of up to about four segments; `Not before:` is waited out by a
background poll with a deadline. The session's permission mode must let the segments' commands run unasked;
what would ask anyway (the session tools) has no place in a chain.

### Engine 2: a subagent per segment (a trial)

A session's own subagents raise no approval and take a model each. A thin session on the cheapest model runs
`begin`, starts a subagent on the segment's model with the task's text and the worktree, and the subagent does
the steps and calls `end` itself (it has the knowledge to give a judged reason); the thin session reads
`status` and goes on. Not known until tried: whether a subagent's work in the lane's worktree and its commits
behave as a session's, what it costs against engine 1, how a subagent's stop reaches the owner. The trial's
result is a status note and, when it works, a section of `rules/chains.md`.

### Engine 3: the runner on the main host

`lanex-chain run <plan> <chain>`: a plain process (started under the host's service manager, outside the
session server, so it outlives every session) that, for each segment, runs `begin`, starts the session program
headless in the worktree on the segment's model with the segment's first message, waits for it under the
segment's limit, and reads the verdict from the record (a segment that exits without having called `end` is a
miss). No session starts another, so nothing asks the owner. On a stop it sets the lane `waiting` and hands one
line to `$LANEX_CHAIN_SEND` (the adopting project's alert sender, as `lanex-watch`'s timer does).

Before it is built, a trial with the owner (it is the lanex plan's Task 17, "the starter's trial", done for
chains): from the session program's documentation and by trying, how a program starts it headless in a folder
on a model with a first message; which permission mode lets a segment work unasked and what it still refuses;
whether the owner sees such a run among his sessions and can speak to it; where its output goes. The runner is
written from what the trial finds; a headless run has nobody to ask, so its permissions are fixed per segment
and `Allowed:` is where they would be read from.

### Engine 4: `tick`

When the lanex plan's queue and dispatcher are built, a chain is a released plan whose release ends at the
chain's last task: `lanex plan` reads the check lines with the others; `approve` is `unhold` for exactly the
chain's tasks, with the fingerprint in the board; `finish` runs `end` first and refuses on a miss; `tick`
starts the next segment; the history and the verdicts are keys and files of the board, shown by the board and
`report`. The chain's files in `$LANEX_HOME/chains/` are read once by that task. This design changes nothing in
the contract (`docs/lanex/`) now; the plan adds a status note to the lanex plan naming what its Tasks 11, 16 and
18 take over, and the contract is changed there, first, as its rule says.

### Engine 5: a batch scheduler (the next phase)

> **Built, 2026-12-10 to 12, in the adopting lab's own repo** (its job runner's design and plan, its
> `docs/jobs.md`): the engine is `jobx`, on a one-machine Slurm cluster that is a second main host off the
> lab's cluster. Three real chains have run on it. The table below held as written, but for three rows: inside
> an approved chain an `Ask:` task is not a held job, its gate (`lanex-chain begin`, exit 5) stops it, and the
> owner's yes is `jobx answer`; `Needs:` stays `lanex`'s claims, made by the job (licences only for slots and
> models); the board stays the truth for lanes, the queue for jobs. The open points, as decided there: the job
> runner has its own login and its own clones, a lane's worktree beside them; a job reaches hosts with that
> machine's own keys (a second main host, as the notes below guessed); a job's rights are fixed at submit from the
> plan on `main` (a `Run:` line per command a fixed job may run; an `Allowed:` line is a script job of its own,
> never run by a model); the owner's side (`approve`, `answer`, `cancel`, each with his words) refuses inside a
> job. What a chain written for jobs must mind is that lab's "Writing a chain for jobs". The coordinator's part
> is in `rules/chains.md`. `jobx` and its tests moved into this repo on 2026-12-12 (`bin/jobx`, beside `bin/lanex-chain`;
> `tests/jobx_test.py`); the lab keeps its role and installs it from its clone of this repo

The owner: "once I have a slurm cluster setup, you could setup jobs/tasks as slurm jobs? and then you're just
feeding/reading from it?" Yes, and the format is kept so that a chain moves with no rewrite. Each segment is a
job that runs the session program headless and ends with `end`'s exit code:

| The chain | The scheduler |
|---|---|
| a segment | a batch job |
| the order, a pass lets the next begin | a dependency on the job before it ending well (`afterok`) |
| a miss, a stop | the job's exit code is not 0; the jobs after it stay pending and never run |
| `Limit:` | the job's time limit |
| `Needs:` (claims, a pool) | licences, features, partitions |
| the approval | jobs submitted held, released on the owner's yes |
| `Ask:` | a held job in the middle |
| the board, the history, the cost | the queue's listing, the accounting's records and comments |
| `answer` after a stop | the job requeued or the dependants released, on the owner's words |

Open, recorded for that phase, not solved here:

- the session program's login and the lane's worktree on a compute node
- how a job reaches the hosts it works on without spreading keys, or drives the main host instead
- permissions fixed per job, since nobody can be asked
- whether the board stays the truth with the scheduler as its engine, or the scheduler's queue becomes the board

**Can a scheduler made for computing carry operations work?** The owner asked: "slurm isn't really designed to
do things like sysadmin, etc...but really no technical reason it can't right? what about users, permissions,
accessing other hosts, etc?" The coordinator's notes, kept as the starting point of that phase; none was tried
here, and each is checked against the scheduler's documentation then:

- **No technical blocker is known.** The scheduler would be the queue, the gates and the history only
- **Users:** a job runs as the user who submitted it, who must exist on the node: the operations user the
  sessions already run as, with its existing rights on the hosts; no job runs as root
- **Permissions:** a partition of its own that only that user's group may submit to, with limits of its own;
  claims as licences; one writer per lane as a job named after the lane that waits for its namesake
- **Reaching hosts:** recommended, the main host is that partition's only node, so a job runs where the keys,
  the secrets and the repos already are and nothing is spread. A separate compute node would be a second main
  host holding copies of the secrets
- **For free:** a start time, a time limit, hold and release, the accounting
- **To watch:** the accounting can store each job's script (keep that off, or keep secrets out of scripts, as
  the rules already ask); a job has no terminal; a job cannot restart its own node; with the main host down its
  jobs wait while the queue is kept elsewhere
- **Tools built for operations work**, for comparison in that phase only: job runners and automation
  controllers with a queue and a history of their own

## Ideas from the scheduler, placed

| Idea | Here |
|---|---|
| A dependency on the job before ending well | the chain itself |
| Hold and release | the approval; `Ask:` |
| The queue's listing and the accounting | the lane's note on the board (`chain <name> 2/3`), `status`, the history in the log |
| A clean-up job when one fails (`afternotok`) | later: a line `On miss: Task <n>` naming one segment that runs after a miss and before the stop, itself approved with the chain. Not in the first build: a clean-up after an unexpected result is the least clear path there is |
| An array | later: one chain over a list of things, each with its own verdicts; with the lanex plan's arrays (its Task 19) |
| Requeue after a host failure | later, with `tick` or the scheduler, and only where `Needs:` allows any host and the segment had not begun; a missed check is never run again by itself |
| A time limit, a budget | `Limit:`; `Cap:` |

## Start conditions

| Condition | Line | Engine 1 | Later engines |
|---|---|---|---|
| after a time | `Not before:` | waited out by a background poll | the queue's reason |
| after the segment before it passed | the chain's order | `begin` refuses | a dependency |
| after another lane's work | `After:` (the lanex plan's line) | not read: such a chain starts when the coordinator's queued condition holds (`coordinator.md`, "Queued work") | `after=` |
| a host or a tool free | `Needs:` | the session claims; held: a stop | the queue's reason |
| a fact about the world | `Start:` | `begin` checks | the job's first command |

## The cost cap

`Cap:` is written from the start and shown in the summary as **not enforced yet**: no program can read a
session's cost today. Until the lanex plan's Task 14, the limits that hold are each segment's `Limit:` and the
watch's `OVER`. From Task 14 on, `end` compares the chain's cost so far with the cap, and over it is a miss.

## The rules

- **`rules/chains.md`**, a ninth file, not imported (read by a session that writes, approves or runs a chain,
  and by the coordinator): what a chain is for and not for, the lines, the summary and the approval, engine 1's
  round, the stop, what a session never does. At most 500 words, counted apart, guarded by
  `tests/rules_test.sh` like the other two
- **One pointer in an imported file** (`models.md`, where the task's lines are named): a chain's lines and the
  file's name, inside the fourteen words that are free; if it does not fit, the limit of the six files rises by
  what it needs and the plan says by how much
- **`rules/coordinator.md`** is full (860 of 860). Its part (show the summary in its own session, relay the
  approval quoted, start the chain's session, a stopped chain is a waiting lane) is a section of `chains.md`;
  the coordinator's file gets no new words
- `template/` holds no plan example, so it gains nothing; `docs/lanex/` nothing yet

## Words (settled 2026-12-10)

> **The owner's yes, 2026-12-10** (in the job runner's design): a *task* is what a plan lists; a *job* is one run
> of something on the queue; a *step* is a checkbox line of a task; a *chain* is tasks approved to run in a row
> (on the queue: jobs joined by a dependency); a *hold* is a job waiting for the owner; *lane* is unchanged.
> **"Segment" is dropped:** a chain's task is a task. `rules/chains.md` says so since 2026-12-12;
> `bin/lanex-chain`'s messages and this design's older text still say "segment" (the same thing). The table
> below is the working list as it stood.

The owner: "we should also establish keywords...task, job, step, etc. but that can be later after we have it
fleshed out more". Working words here, to be settled with him once the shape has been used:

| Working word | Means | In the plans today | In a scheduler |
|---|---|---|---|
| chain | tasks approved to run in a row | (a released plan, in the lanex design) | jobs joined by dependencies |
| segment | one task of a chain | task | job |
| step | a checkbox line of a task | step | (a job's step) |
| check, gate | a line that decides whether the chain goes on | - | the job's exit code |
| verdict | pass, miss, needs the owner | - | the job's end state |
| engine | what starts the segments | - | the scheduler |
| lane | a stream of work, its worktree and branch | lane | (an account, a working folder) |

## What is left to the builder

The script's inner shape; the record's keys; the exact words of each message (the tests fix them); how the
summary is laid out; the tests' cases beyond the ones the plan names.

## Calls made here, for the owner's eye

- **A session never rewrites a check or a later segment's lines**; `{name}` and a stop take that place
- **`Allowed:`, `Ask:`** as the two ways an irreversible step lives in a chain; by rule, not by a lock
- **After a stop only the owner's recorded words move the chain** (`answer`, `answer --accept`, `cancel`)
- **A segment ends merged** (`lanex merge` after each pass), as every task does
- **The cap is written and not enforced** until the lanex plan's Task 14
- **The runner (engine 3) is this plan's "dispatcher on the main host"**; `tick` stays the lanex plan's. The
  plan builds the checker, `OVER`, the rules and a first real chain under engine 1; then the two trials; then
  the runner, whose starter command is written from its trial's status note
- **The files a check calls go into the fingerprint**, found by their paths in the command
- **A stopped chain may be approved anew** and keeps the passes of segments that did not change
- **The check's forms** (`exit`, `=`, `in a..b`, `~`), units compared as text, 60 seconds per check
- **A ninth rule file** of at most 500 words, and one pointer line in `models.md`
- **`Notify: end`** as the default: one notification when a chain is done, one at every stop
