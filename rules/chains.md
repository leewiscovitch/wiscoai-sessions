# Chains

Tasks of a plan the owner approved to run in a row. Not imported.

- **For a clear path only.** Design, a puzzling failure, the owner's eyes: a hand-over.
- **A chain's task** has a `Limit:` and at least one check, each on its own line:
  `Start:` (before it begins), `Expect:` (at its end), `Judge:` (as `Expect:`, with an outer bound inside
  which the session may accept a value, with reason), `Allowed:` (an irreversible command, word for word),
  `Ask:` (the chain holds for the owner), `Not before:`. A check is a command in backticks and a test
  (`exit 0`, `= text`, `in 90G..120G`, `~ regex`; the last three judge the output, exit 2 and up misses); it only reads. A file it runs that the task
  writes is named in the task's `Writes:`, else the fingerprint moves: a stop.
- **The chain's line** before its first task: `Chain: <name> · Tasks 2-4 · Cap: 15`.
- **Approval.** The plan on `main`, the lane open: `lanex-chain show <plan>`'s summary goes to the owner
  whole, as approve / edit / cancel; his yes: `lanex-chain approve <plan> --words "<his words>"`
  (`--through <n>`: that far). An edit after: a new approval.
- **A session never changes a check,** a bound, a fingerprinted file or a later task's lines, and never
  records words the owner did not say.

## Running one

1. `lanex-chain status`: a task begun, not ended, is reported, never continued.
2. Per task: claim its `Needs:`; `lanex-chain begin <n>`; the steps, each committed; `lanex-chain end <n>`.
   Exit 6: look at the value; `end <n> --judged <name> "<reason>"` only when the chain's rest still
   holds, else `lanex-chain stop "<why>"`.
3. Before anything irreversible not on this task's `Allowed:` line, or outside the plan:
   `lanex-chain stop "<why>"`.
4. A pass: `lanex merge` if it committed; release what the next task does not need; the next `begin`, no
   closing message.
5. **A stop**: the lane is already `waiting`. A log entry (what ran, `lanex-chain status --markdown`, what is
   only on a host, the question), pushed; one notification; the question last, the turn ended. His answer:
   `lanex-chain answer <n> --words "<his words>"` (`--accept`: as it is), then `end` or `begin` again. A
   check or a task is never run again by itself.
6. **The end:** the log entry with the table; one notification unless `Notify: miss`; the hand-over block.

## The coordinator

Shows the summary, relays the approval quoted, starts the chain's session on its model. A stopped chain is
a waiting lane. `OVER <lane>`: a task is past its limit; look, then one message or the owner.

**With a job runner** (`jobx`): work that fits a job is submitted, no session: `jobx submit --chain <plan>`,
or `<plan> <task>`. Jobs never merge: `lanex merge` after. `jobx queue --needs-owner` beside the board, put
to the owner. His answer, never inside a job: `jobx approve`, `answer` or `cancel`, with
`--words "<his words>"`.

A task that stopped on a tools or environment fault before any of its work ran: the coordinator fixes the
fault (a routine deploy of merged code) and runs the task again, the approval words quoting the reason, and
tells the owner after (the owner, 2026-12-13: "rule ok"). A task whose work ran and missed a check waits
for the owner.

## Never

- Begin a task after a miss, or pass a gate except by `lanex-chain`
- Put a step in a chain whose effect cannot be shown at its approval
