# Chains

Tasks of a plan the owner approved to run in a row. Not imported: read by a session that writes, approves or
runs a chain, and by the coordinator.

- **For a clear path only.** Design, a puzzling failure, anything that needs the owner's eyes: a task with a
  hand-over, not a segment.
- **A segment is a task** with a `Limit:` and at least one check, each on its own line:
  `Start:` (holds before it begins), `Expect:` (holds at its end), `Judge:` (as `Expect:`, with an outer
  bound inside which the session may accept a value, giving its reason), `Allowed:` (an irreversible command,
  word for word), `Ask:` (the chain holds there for the owner), `Not before:`. A check is a command in
  backticks and a test (`exit 0`, `= text`, `in 90G..120G`, `~ regex`); it only reads.
- **The chain's line** stands before its first task: `Chain: <name> · Tasks 2-4 · Cap: 15`.
- **Approval.** The plan is on `main`, the lane open. `lanex-chain show <plan>` prints the summary; put it to
  the owner whole, as approve / edit / cancel; on his yes, `lanex-chain approve <plan> --words "<his words>"`.
  Any edit after that needs a new approval.
- **A session never changes a check,** a bound, a fingerprinted file or a later segment's lines, and never
  records words the owner did not say.

## Running one

1. `lanex-chain status`: a segment begun and not ended is reported, never continued.
2. Per segment: claim what `Needs:` names; `lanex-chain begin <n>`; the steps, each committed;
   `lanex-chain end <n>`. Exit 6: look at the value; `end <n> --judged <name> "<reason>"` only when the rest
   of the chain still holds, else `lanex-chain stop "<why>"`.
3. About to run something irreversible that is not on an `Allowed:` line of this segment, or anything
   outside the plan: `lanex-chain stop "<why>"`.
4. A pass: `lanex merge` if it committed; release what the next segment does not need, the next `begin`. No closing message
   in between.
5. **A stop**: the lane is already `waiting`. A log entry (what ran,
   `lanex-chain status --markdown`, what is only on a host, the question), pushed; one notification; the
   question last, the turn ended. On the owner's answer: `lanex-chain answer <n> --words "<his words>"`
   (`--accept` when he takes the value as it is), then `end` or `begin` again.
   A check or a segment is never run again by itself.
6. **The end:** the log entry with the table; one notification unless `Notify: miss`; the hand-over block.

## The coordinator

Shows the summary in its own session, relays the approval quoted, starts the chain's session on the
segments' model. A stopped chain is a waiting lane. `OVER <lane>` from the watch: a segment is past its
limit; look, then one message or the owner.

## Never

- Begin a segment after a miss, or pass a gate by any way but `lanex-chain`
- Put a step in a chain whose effect cannot be shown when the chain is approved
