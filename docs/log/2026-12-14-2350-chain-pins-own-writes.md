# 2026-12-14 · lane chain-pins · a segment's own writes no longer stop its chain

Model: opus. The lane was reopened by the coordinator, relaying the owner's yes ("Approve as is", about 23:42 UTC)
to "chain-pins fixes the self-changing fingerprint". Code, tests and docs only: no host changed.

## Why

A chain's Task 4 adds a row to the project's check script and runs that script; its `Writes:` names it. The
chain stopped at `lanex-chain end 4` with "the chain changed since it was approved": the fingerprint hashes every
file a segment's commands run, so the task moved its own fingerprint, and would do so on every run. Its Task 5
has the same shape (it edits a tool its test runs). jobx's step 0 would have stopped the next job for the same
file too, since the file was in the manifest's pins.

## Done

- **`bin/lanex-chain`:** `begin`, once its gate has held, keeps the hash of every fingerprinted file
  (`<lane>.begin`). At `end`, at an `approve --through` while the segment runs, and at a second `begin` of the
  same task, a fingerprint that differs passes only when (`own_check`):
  - each file that differs is named by the segment's own `Writes:` (read now by lanex-chain too: patterns, `*`
    crossing `/`, as jobx reads them),
  - the file was there at the begin (a file it made is taken as absent; a deleted one is never own),
  - with those files at their begin hashes, the chain's fingerprint is the approved one.

  The pass writes an `own` history line naming the files, and their contents become the approved ones for the
  rest of the chain.
- **`bin/jobx`:** step 0 takes a pinned path that differs as the chain's own (`own_writes`) when a step up to this
  one names it in `Writes:` and main has not changed it since the approved commit. It says so:
  `step 0: written by the chain itself: <paths>`.
- **The safety case:** `docs/jobx/pins.md` "A chain's own writes". What is left: a session could weaken a check it
  was approved to edit, and no later automatic check catches that by itself. The `own` line and the step 0 note
  point a reviewer at the diff, and a plan that keeps its check scripts out of `Writes:` keeps the old stop.
- **`rules/chains.md`:** a check "runs no file its task writes" became "a file it runs that the task writes is
  named in the task's `Writes:`, else the fingerprint moves: a stop". The guarded phrase in `tests/rules_test.sh`
  was changed with it.
- **Tests, each seen failing first:** 9 cases in `tests/lanex_chain_test.sh`:
  - own write, a glob, no `Writes:`, `Writes:` elsewhere,
  - an own write plus a text change, an outside change after an own pass,
  - a miss then the owner's answer, an `approve --through` mid-segment.

  3 cases in `tests/jobx_test.py`: an earlier step's write, a later step's write, main changed it too.

## Next

Deploy needs nothing beyond the hosts following main: lanex-chain runs from the rules clone, and role jobx
copies jobx at its next run (the lab's side, its own lane, does that).

Next block: none in this lane; the lab's side of chain-pins merges and deploys once the running chain has ended, model sonnet.
