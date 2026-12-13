# 2026-12-13 06:24 UTC · lane jobx-place · jobx run starts from main when the lane is all on main

Model: opus, a job on the queue (job 141), plan `2026-12-13-jobx-place` Task 1.

## Done

- `Runner.place`: when `git cherry origin/main origin/<lane>` shows no `+`, the run starts from `origin/main`
  (fast-forward, else `git reset --keep`; the worktree is clean by then) with the note "origin/<lane> is all on main
  by content; started from main". A worktree holding a commit not on main is refused, nothing moved. A lane with a
  commit not on main behaves as before (ff-only to `origin/<lane>`, or the refusal)
- `Runner.push`, the choice: after such a start, a run that committed gets `git merge -s ours` of the stale
  `origin/<lane>` at its end, on the lane branch only (tree the run's own), so the push of `HEAD:<lane>` is a
  fast-forward; nothing forced, history kept. A run with no commit pushes nothing, as before
- Tests: five in `tests/jobx_test.py` (the plan's cases 1 to 5; case 5 stands in `lanex merge` by its own
  `git rebase -q origin/main`: no conflict, only the run's commit left). Docs: `bin/jobx`'s head, AGENTS.md

## Checks

- Expect `bash tests/jobx_test.sh` passes: **not held here**. This job runs in a Slurm cgroup (`job_141`) and jobx
  refuses `submit`/`run` there by design, so 185 of 205 tests fail. The unchanged HEAD fails the same 180 the same
  way, and the 5 new ones are refused at `submit`. The fence was not worked around
- The same five cases (plus "no commit, nothing pushed" and case 3's refusal) passed in-process: a scratch harness
  outside the repo that calls `Runner.place`/`push` on real bare origins
- Every other `tests/*_test.sh`: exit 0 (14 scripts)

## Open

- Someone outside a Slurm job runs `bash tests/jobx_test.sh` before merging; `lanex` itself was not run on a lane
  with the `-s ours` merge (only its rebase, stood in)

Next block: the merge of lane jobx-place, after `bash tests/jobx_test.sh` outside a job, model opus.
