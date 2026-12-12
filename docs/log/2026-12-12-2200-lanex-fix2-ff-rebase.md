# 2026-12-12 22:00 UTC · lane lanex-fix2 · merge's fast-forward under the lock, a failed rebase stops

Model: sonnet, started by the coordinator with the owner's yes (tooling fixes first).

## Why

Lane jobx-credit saw the merge's own fast-forward of the main checkout complain after a push landed on main; lane
postgres saw a branch left stale while the command went on.

## Found

- The merge lock was already held to the process's exit in both lanex (`trap` / `defer`), so it was not let go
  early by this code. What fails is the fast-forward itself: a plain `git commit` on the main checkout takes no
  lock, so a commit made during the check leaves `main` unable to fast-forward to the lane (exit 3, hint text).
  A `lanex push` from a version before the lock (`ab80d13`) could do the same.
- Only the conflict path named files; a rebase refused for another reason (an untracked file in the way) said
  "conflicts ... in: -" and gave no file. No call ignored a rebase's failure (the other `rebase` uses are
  `memory-sync`'s, which aborts and tells the owner); `git pull --rebase` is nowhere in the code.

## Done

Tests first, in `tests/lanex_merge_test.sh` and `tests/go/merge_test.sh` (both failed on the old code):
`merge_ff_after_local_commit`, `merge_rebase_refused`. Then one helper each in `bin/lanex` and
`internal/lanes/merge.go`: `rebase_in`/`rebaseIn` (every rebase of merge and push; any failure aborts, exit 1, git's
words) and `ff_main`/`ffMain` (the main checkout's fast-forward, under the lock: fetch, `origin/main`, or main's own
commits replayed onto it). `docs/lanex/commands.md` and the script's head updated.
