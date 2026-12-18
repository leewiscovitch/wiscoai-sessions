# 2026-12-18 · lane jobx-base · a job's place holds main

Model: opus. A stability fix, no plan (this entry is its record). Started by the coordinator; the owner's yes, in
its session, 2026-12-18 about 12:40 UTC, to its proposal "jobx should refuse a job whose worktree on the job runner
isn't on main": "start on the things that don't need me".

## The fault

Found by the coordinator (the lab's log, 2026-12-18 05:25 UTC): a lane merged to main by rebase or cherry-pick left
the job runner's worktree and `origin/<lane>` on old history, and `jobx submit` ran job 418 there, 33 files behind
main, without the previous task's work. `origin/<lane>` was a hand merge of two tasks whose content main had taken
by cherry-pick (a conflict resolved, so other patches): `git cherry` showed `+`, `place` called it work of the
lane's own and fast-forwarded to it. Jobs 415 and 417: a session pushed the lane during the run, the run's push was
refused.

## What `jobx` does now (the choices)

- **"All on main by content"** is `git cherry` with no `+`, **or** its tree: `git merge-tree --write-tree
  origin/main <ref>` gives main's own tree (merging it changes nothing). Such a lane starts from main, and its stale
  branch is deleted by lease and replaced at the push, as for a rebase-merge (plan 2026-12-13-jobx-place).
- **The place holds `origin/main`**, whatever its start: behind main, a fast-forward; with work of its own (a chain's
  earlier task pushed, not merged yet), `origin/main` merged in, a merge commit `Merge origin/main into <lane> (jobx:
  a job's place holds main)`, pushed with the run's commits. Not a refusal: a chain's lane is behind main whenever
  another lane merges, and every later task would stop. Never a rebase or a force; `lanex merge`'s rebase drops the
  merge commit.
- **A conflict is refused**, the merge aborted, nothing begun, the lane set `waiting` with the line, and the commands: `git fetch origin && git merge
  origin/main`, resolve, commit, `git push origin HEAD:<lane>` (or `lanex merge`), then again. `submit` refuses the
  same conflict first, read only (`merge-tree` on the clone's refs), "nothing submitted".
- **`Writes:`** holds only the run's own commits: no merges, none on main (`git log --no-merges HEAD ^<up>
  ^origin/main`), so main's files merged in are not "committed outside Writes:".
- **The push reads origin as it is then** (a fetch first): an `origin/<lane>` not in the run's head but all on main
  by content (pushed and merged by a session during the run) is deleted by lease and the head pushed as a new branch;
  one with work of its own is never overwritten (the push refused, the job fails loudly, as before).
- Unchanged: a worktree diverged from `origin/<lane>` is refused (`not at origin/<lane>'s head`); a local commit not
  on main is never lost.

## The checks

- 8 new tests in `tests/jobx_test.py` (job 418's shape starts from main and its stale branch is replaced; a lane
  behind main gets main merged in and pushed; a conflict refused at the run and at submit; the race of jobs 415 and
  417; `Writes:` with main merged in, seen failing with the old diff too); the old "work not on main unchanged" test
  now expects the merge. All 7 new run tests seen failing first. Two pins tests (another lane's vars; a written
  file main changed too) had the lane and main edit one file: now a conflict at the place, so each lane edit was
  made conflict-free, the test's point kept. Main merged in reaches step 0: main's change to a pinned file stops a
  chain (exit 7), as the pins design already counts a change come in from main.
- The full `tests/jobx_test.py` and `./test`: see the merge.

## Next

Deploy to the job runner from the lab: its rules clone on main (the quarter-hour timer, or a pull), then `jobs.yml
--limit <runner> --tags jobx`, dry run first.
