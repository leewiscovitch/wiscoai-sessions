# 2026-12-14 · lane jobx-place · a run starts from origin/main when the lane has no branch on origin

Model: sonnet. Bug (kord, 2026-12-14): `Runner.place` moved the lane's worktree only when `origin/<lane>` existed; with
no such branch (work all on main, branch deleted) the worktree stayed at an older commit and a chain's Task 1 ran
stale code twice. Fix: with no `origin/<lane>`, a worktree whose head is all on main by content (`all_on_main("HEAD")`)
goes to `origin/main` by `from_main()`; a worktree with commits of its own (a stopped run's) stays as it is (never
lose work; five existing tests need that). `from_main` no longer assumes `origin/<lane>` exists. The rule text in
`bin/jobx`'s head is updated. `submit`/`approve` (`stale_to_main`) already handled a missing `origin/<lane>`: no change.
Test: `test_place_no_origin_lane_worktree_behind_main_moves_to_main`. `jobx_test.py`: 251 OK.

## Next

- `tests/no_lab_values_test.sh` fails on main: `docs/log/2026-12-14-0445-chain-check-docs-push.md:17` names a lab
  checkout. Not this lane's file; its owner reword it (a new entry, the history stays).
- Deploy: not while jobs run; kord arranges it (role `jobx` copies from the clone).

Next block: deploy of the merged commit, by kord on `admin`, model sonnet.
