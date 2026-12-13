# 2026-12-13 · lane stability-1 (closed) · six stability fixes from the day's runs

Model: opus. The owner's yes, relayed by the coordinator: "yes 1 is approved". Each fix its own commit and merge;
the project's own side of fix 1 in its repo (its `.lanex/check`), merged there.

## Done

1. **A retry checks what failed again.** `lanex merge` gives every `.lanex/check` `LANEX_CHECK_FAILED=<state>/checks/<lane>`,
   a file the check owns: it writes what failed and reads it at its start; merge removes it once merged, `close`
   with the lane (`docs/lanex/commands.md` "What failed"; bash `lanex` only). Found: a lint fix made after a failed
   lint was checked by the quick tests only. Test `merge_failed_again`
2. **Stale commits left out.** Before its rebase, `merge` drops the lane's commits whose change (patch-id of the
   patch without context) is on `origin/main` since their fork point, naming each (`rebase -i`, its todo edited).
   Found: a lane holding its pre-merge commits again (a job's head merged back) replayed them and conflicted; the
   workaround was cherry-pick and `lanex push`. Test `merge_drops_stale` (reproduced the conflict first)
3. **`jobx submit` and a stale worktree.** Reproduced: after a rebase-merge the board's worktree held the old lane
   head, and `submit --chain` refused ("not the one on main"). `submit` and `approve` now make the move a run's place
   makes (clean, its head and `origin/<lane>` all on main by content: fast-forward, else `reset --keep`); work not on
   main is refused as before. Two tests in `tests/jobx_test.py`
4. **The page shows a stopped chain with no job left.** `jobx gate list` read only the queue; it now asks
   `lanex-chain status` for each lane with chain jobs in the index and lists a stopped chain that is not queued
   under Stopped, with its tasks, jobs, last history line and the cancel line (no button: the gate's power is
   unchanged). The page itself needed no change
5. **`rules/chains.md`:** a check runs no file its own task writes (it moves the fingerprint: a stop). 499 words
6. **`tests/lanex_chain_test.sh` under load.** It has no sleep of its own; each `lanex-chain` call costs 1 to 5 s
   of CPU (traced: 3m48 at load 5). Its one timing bound (a check with a background child, 2 s; the form, 10 s)
   failed on a loaded host: now 20 s and 90 s against a child of 120 s. Idle time unchanged. The test is still
   slow by its many calls; making `lanex-chain` cheaper is left

## Needs deploying to the job runner (asked of the owner by the coordinator)

- Fixes 3 and 4 are in `bin/jobx`: the job runner's copy comes from its clone by the project's role (pull the clone,
  then the role); nothing was deployed from this lane
- Fixes 1 and 2 are in `bin/lanex`, which hosts run from the clone: live where the clone follows main

`./test` at the end: all pass (14 min 47 s at this load).

Next: nothing planned.
