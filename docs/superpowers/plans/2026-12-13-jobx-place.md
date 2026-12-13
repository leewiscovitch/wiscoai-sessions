# jobx: a lane's place when its branch is all on main (one job)

> Written by the lab's coordinator on 2026-12-13, the owner's yes; run as a job on the job runner overnight, merged by a
> session in the morning (jobs never merge). A stability fix: it comes before new work.

**Problem.** `lanex merge` rebases a lane onto `origin/main`, so the lane's commits reach main under new hashes,
while `origin/<lane>` keeps the old ones (nobody force-pushes). `jobx run`'s `Runner.place` then does
`git merge --ff-only origin/<lane>` in the lane's worktree and refuses when that is not a fast-forward. It hit
three times on 2026-12-13 (the lab's log of that night): job 129 (a lane's Task 3: the
board's worktree had been moved to main by hand, `origin/<lane>` held Task 2's pre-rebase commit), job 130 (the
same lane again), and another lane's close. The way round tried by hand (`merge -s ours` of the stale head)
broke the next `lanex merge` (its rebase replayed the stale commit).

### Task 1: `place` starts from main when `origin/<lane>` is all on main by content

Model: opus · Needs: nothing · Limit: 90m

You are a job: nobody can be asked. You change only this repo's `bin/jobx`, its tests and its docs; you push
nothing but your lane's branch (jobx does that), and you never force anything or rewrite history.

- [x] **Step 1:** Read `bin/jobx`: `worktree()`, `Runner.place`, and the push at the end of a run
  (`git push -q origin HEAD:<lane>`, ~line 1512), and how `tests/jobx_test.py` builds its git fixtures.
- [x] **Step 2: tests first, seen failing** (`bash tests/jobx_test.sh`). The cases, each with a real bare
  "origin" in a temporary directory:
  1. `origin/<lane>` holds commits whose content is all on `origin/main` under other hashes (a rebase-merge),
     the worktree at the old lane head: the run starts, and its place is `origin/main`'s head (a note says
     "origin/<lane> is all on main by content; started from main").
  2. The same, but the worktree had been moved to `origin/main` by hand (job 129's case): it starts, at main.
  3. `origin/<lane>` has a commit that is **not** on main (`git cherry origin/main origin/<lane>` shows a `+`):
     unchanged behaviour, a fast-forward to `origin/<lane>` or the refusal as today.
  4. The worktree has a local commit not on `origin/<lane>` nor on main: refused as today (never lose work).
  5. After case 1, the run's push of `HEAD:<lane>` must not be refused as a non-fast-forward: decide how (for
     instance the new head made a descendant of the stale `origin/<lane>` by a merge commit whose tree is the
     run's own, `git merge -s ours origin/<lane>` **on the lane branch only, at the end of the run**, which keeps
     history and is never seen by main's rebase because `lanex merge` rebases only commits not on main by
     content; or the push skipped with a note and the lane left for the merging session). Write your choice and
     its reason in the docstring and in the test's name. It must not make the next `lanex merge` conflict: try
     that in the test if `lanex` can be stood in, else say so in the log.
- [x] **Step 3:** The code, until `bash tests/jobx_test.sh` passes; then every `bash tests/*_test.sh` you can run.
- [x] **Step 4:** Docs: the jobx section that describes the place (README/AGENTS or the docs the repo keeps for
  jobx: `grep -rn "ff-only\|its place" --include=*.md .`).
- [x] **Step 5:** Commit (only these files). A short note of what you chose and what the merging session must
  check, in the commit message's body. The last line of your last message is `verdict: pass` or `verdict: fail`.

Expect: `bash tests/jobx_test.sh` passes.

**Status (2026-12-13, the merging session in lane `jobx-place`):** Task 1 done. Job 141 wrote it (its `fail` was
only the Expect line: the tests refuse inside a Slurm job by design; they pass outside one). Changed at review: the
push's `merge -s ours` of the stale head (case 5) kept the stale commits reachable from the lane, and `lanex merge`'s
rebase (`git rebase -q origin/main`) replays them, a conflict once main has changed their lines since (shown in a
scratch repo; last night's approvals merge). Now the stale `origin/<lane>` is deleted, by lease and only while still
all on main, as `lanex close` does, and the run's head pushed as a new branch; `origin/<lane>` moved during the run:
nothing pushed. Case 5's test makes main change the stale line before the stand-in rebase.
