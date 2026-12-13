# 2026-12-13 00:45 UTC · lane approvals-s · an approval's size, the approvals log, the queue by chain, `Model: none`

Model: opus, on the owner's admin host, started by the coordinator: the lab's approvals plan, Task 1 (this repo's
half; the role and the proof are the lab repo's lane `approvals`). Tests first, each seen failing on the old code.

## Done

- **`lanex-chain approve ... --through <n>`**: the record's `through` (absent in an older record: the last task);
  `status` prints `approved through Task <n> of <last>` when it does not reach the end. On a **running** chain an
  approval only moves `through` forward (same fingerprint; a changed chain or a step back: exit 1). `begin` past
  `through` is a stop (exit 5, `past the approval`) that the owner's `answer` lifts for that one task.
- **`jobx approve <chain> --through <n> | --next [--via <way>]`**: `lanex-chain approve` with `--through` unless it
  reaches the last task (not called when the chain is approved that far already: a half-failed release goes on);
  the jobs of the range released, each comment `approved: <words> [<chain> <a>-<b> of <k>, <print>, <way>]`; what
  still waits is printed with its commands. `--through`/`--next` on a job's id: exit 2.
- **The approvals log** (`approvals_log`, default `/var/log/jobx/approvals.log`): one JSON line per approve or
  cancel, appended by `sudo tee -a` after the releases (unwritable: exit 3, the releases stand).
  `jobx history --approvals` reads it, no `sacct`.
- **A pass that ends the range** (`Runner.range_end`): the next task's first job marked `waits for the next
  approval`, a hook line `held ...`, the lane `waiting`.
- **`jobx queue`**: a chain is one block (header with its state, tasks, `ASK:`, jobs, a script's command, the four
  ready commands or the stopped chain's look/answer/cancel); jobs of no chain as before; `--flat` is the old output.
- **`Model: none`**: a task of script jobs only (its `Allowed:` lines; the first opens the gate, the last closes it);
  without `Allowed:` or with `Run:`: exit 2.
- `rules/chains.md` (499 of 500 words), `AGENTS.md`, both scripts' heads.

## Rulings (the plan's text bent, each small)

- An approval while a segment is begun is no longer refused (the older test said exit 1): it only moves `through`,
  as the plan's extend path needs; the record is otherwise untouched (the test now checks that).
- `chain_state`'s `through` is `None` (the whole chain) when the status has no `approved through` line, not "the
  last task listed": a status that lists fewer tasks must not read as a part approved.
- `range_end` sets the lane with `lanex state` itself (jobx had no such path); the run-order tests skip the extra
  `lanex-chain status` call.
- Part D's "Task 7 with a `Run:` line" is a Task 9 of its own in the tests' plan; the new needs-owner test is
  `test_queue_needs_owner_grouped` (the old name was taken); `test_approve_a_job` picks the release among the sudo
  calls that are not the log's `tee`.
- Two commits (`lanex-chain`, then `jobx`), not four: the parts share files.

## The review (one fresh reviewer, fable, on the whole diff)

Fixed, each with a test seen failing first: the range's tasks come from the rules (root's), not the index (a job
could rewrite the index); a release that fails half-way still logs what went (`try/finally`); `range_end` finds the
next task's job in the queue whatever its id (an answer's job has a later one) and tells the owner even with none;
`submit --chain` of a chain approved part way holds the tasks past `through`; `cancel` closes the chain's record
before the log (an unwritable log ends nothing); `--via` by `fullmatch`; in `lanex-chain`, a size stop on an `Ask:`
task shows the question (one answer lifts both) and a `through` that is no task fails closed (exit 3).

Left, minor: the stopped block's `jobx answer <id>` can name an answered job's old id; `queue` reads "held" from
the rules and the index, not Slurm's state, and sorts tasks by number; two runs of one chain both still queued are
mixed (refusing a second submit while one is queued would end it); `via` is a claim, not evidence, until the
page (Task 8). A job that sets its index's `key` to another job's is out of reach of the rules check: the deny
list's `Edit(//var/lib/jobx/**)` is the fence, Task 9's reviewer tries it.

## Next

The lab repo's lane `approvals`: role `jobx` (the log's folder and file), the trial chain, the proof on the board
with the owner's three approvals.
