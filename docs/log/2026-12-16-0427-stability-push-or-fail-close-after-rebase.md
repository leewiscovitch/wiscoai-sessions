# 2026-12-16 · lane stability · jobx push or fail; lanex close after a rebase

Model: opus, a session (no plan; the owner's yes to kord's overnight lineup, item 1, 2026-12-16 about 04:12 UTC:
"Approve as is"). Needs: nothing; no running job and no other lane's branch touched.

## (a) jobx: a run's commit is pushed and verified, or the job fails

- **Why it could skip:** `Run.push()` ran `git push` and only noted its exit (`pushed 1 commit(s): exit 1`); the
  job's exit stayed 0. Job 356 (2026-12-15) is that case: the lane's own push reached `origin/<lane>` first, the
  run's push was refused as not a fast-forward, the job passed with its commit only on the runner, and the next
  job failed at its start (the worktree diverged). The same silence on the stale-branch path: "origin/<lane>
  moved during the run: nothing pushed" and a refused delete both ended in exit 0.
- **The tests first** (`tests/jobx_test.py`): `test_push_raced_by_the_lanes_own_push_fails_loudly` (job 356's
  race), `test_push_refused_by_the_remote_fails_loudly` (a `pre-receive` hook that refuses),
  `test_push_verified_on_the_remote`, and the old `..._origin_lane_moved_during_the_run_pushes_nothing` now wants
  exit 1. Seen failing: exit 0 and `pushed 1 commit(s): exit 1`.
- **The fix** (`bin/jobx`): `push()` returns why the commits stay local, or nothing; `verify_push()` fetches
  `origin/<lane>` back and wants HEAD in it (`origin/<lane> holds <sha>`); `pushed(code)` wraps every call: on a
  why, the line `the commit is only local: <sha> in <worktree> (<why>); push it by hand: git -C <worktree> push
  origin HEAD:<lane>` on stdout and stderr, the chain stopped when the run had passed, exit 1 (a stop's own exit
  kept). Never forced, no rebase of its own: the commits stay in the worktree. jobx's head says so.

## (b) lanex close: pre-rebase copies are superseded, not unmerged work

- **The real case, read back:** lane netbox's old `origin/netbox` tip (`57fb7dd`, "netbox: main merged in") was
  still among the lab clone's unreachable objects. `git cherry` on it: 10 commits `+`. They came from before
  lanex merge's rebase, merged back into the lane's branch by a session; main holds every file in a newer form.
- **The check** (`superseded()` in `bin/lanex`, `supersededCommits` in `internal/lanes/close.go`): each `+`
  commit file by file, in main's history since that commit's merge base with main: the same patch for that file
  alone (`git patch-id --stable`), or the same blob, or a deletion main shares. Every file on main: superseded,
  said on stderr, the branch removed. Anything else (or a commit with no parent): real work, refused, each
  commit named with at most five files, and the owner's two commands (`git log -p main..origin/<lane>`, `git push
  origin --delete <lane>`). On netbox's real tip, in a throwaway repo borrowing the clone's objects: all 10
  superseded, 2.4 s.
- **The tests first:** `close_pushed_superseded` (two commits, main takes them in one and edits one later) and
  `close_pushed_superseded_and_real` (one of each: refused, the real one named), in `tests/lanex_merge_test.sh`
  and `tests/go/merge_test.sh`; seen failing on both lanexes, then passing. The contract: `docs/lanex/commands.md`
  "`lanex close`", "`origin/<lane>` and a rebase".
- A slip, put right at once: a `git branch -f` meant for the throwaway repo ran in the lab's main checkout and
  made a local branch `stab-tmp-main`; deleted a second later, never pushed.

## The checks

- `tests/jobx_test.sh` after the fix: `Ran 266 tests in 557.671s`, `OK`.
- `./test` on both commits: exit 0, 27 test files `pass` (jobx, the lanex tests, the Go build and its behaviour
  tests, the rules at 1733 words, no lab value), 18 min 16 s.
- `shellcheck -S warning` on `bin/lanex`, `tests/lanex_merge_test.sh`, `tests/go/merge_test.sh` (`-x`): clean; the
  info notes left are older than this lane.

## Next

Lane jobx-credit Task 9 waited on this merge. The hosts take both fixes from main at their next session (jobx
on the job runner by its role's copy from the clone). The lane holds nothing; nothing is only on a host.
