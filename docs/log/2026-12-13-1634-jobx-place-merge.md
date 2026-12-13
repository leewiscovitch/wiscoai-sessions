# 2026-12-13 · lane jobx-place · job 141's change reviewed; the push deletes the stale branch instead of `merge -s ours`

Model: opus, the merging session on the owner's admin host. Plan `2026-12-13-jobx-place` Task 1 (job 141 wrote it).
The owner's yes on the changed case 5: "Approve as is" (2026-12-13, about 17:00 UTC, to the coordinator, relayed).

## Done

- `./test` outside a Slurm job: job 141's tests pass here (its `fail` was only the tests' fence inside a job)
- Reviewed `place()`: the dirty check comes first; `git reset --keep` to `origin/main` only once `git cherry
  origin/main HEAD` shows nothing of the worktree's own; a commit not on main is refused, nothing moved. Kept
- **Changed, case 5:** the `merge -s ours` of the stale `origin/<lane>` at the run's end kept the stale commits
  reachable from the lane. `lanex merge` rebases with a plain `git rebase -q origin/main`, whose merge base is then
  the run's start, so the stale commits are replayed: dropped while main is unchanged (what the job's test tried),
  a **conflict** once main changed their lines (a scratch repo showed it; last night's approvals merge was that).
  Now `push()`, after a start from main and only when the run committed: fetch, and while `origin/<lane>` is still
  the stale head and still all on main by content, delete it (`--force-with-lease=<lane>:<stale>` on the delete: a
  lease, nothing overwritten; what `lanex close` and the coordinator do with such a branch), then push `HEAD:<lane>`
  as a new branch. Moved during the run: nothing pushed, the commits stay in the worktree, a note says so
- Tests: case 5 rewritten (main changes the stale commit's line before the stand-in rebase: clean, only the run's
  commit); a new one for `origin/<lane>` moved during the run. Both fail on the job's version. AGENTS.md, `bin/jobx`'s
  head and docstrings say the new choice

## Note

- A lane's own checkout after `lanex merge` is the rebased branch (on main), so it fast-forwards to the new
  `origin/<lane>` a job pushed

Next block: nothing planned in this plan; lane jobx-place closed, model sonnet for any follow-up.
