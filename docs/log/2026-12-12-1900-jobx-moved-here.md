# 2026-12-12 19:00 UTC · lane jobx · `jobx` and its tests moved here (`bin/jobx`)

Model: opus, a headless run on the API credit, started by the coordinator on the main host with the owner's yes
("Both now" to the job runner plan's last task; "Approve" to this run). Nobody could be asked. The same run
worked the adopting lab's lane for the other half of that task.

## Done

- **`bin/jobx`** (the chains design's engine 5) and **`tests/jobx_test.py`**, copied from the lab's repo at its
  commit `adf4e929` (the last to change either file; seventeen commits made it there since 2026-12-10). A copy,
  not a subtree split: the files were two of a large repo's `tools/`, and a split of single files keeps nothing a
  copy does not. `tests/jobx_test.sh` runs the Python tests for `./test` (98 tests, about 3 minutes idle, 9 on a
  loaded host).
- **The owner, not a name:** the queue says "held for the owner", the `--words` hint "<what the owner said>"; the
  setting `owner_licence` and the plan word `Needs: owner`. **The older names still work** (`--needs-lee`,
  `Needs: lee`, the setting `lee_licence`), so a host's settings and plans need no change on the day: two tests
  first, seen failing, then green.
- `README.md` (a row for `bin/jobx`), `AGENTS.md` (where it came from, the older names, not inside a Slurm job),
  the chains design's "Engine 5" (moved).

## Worth knowing

- **`tests/jobx_test.sh` cannot pass inside a Slurm job:** `jobx` refuses its owner's commands there by its own
  cgroup, by design. A project that runs `./test` as a job must leave it out.
- No `.lanex/check` here: `lanex merge` runs nothing, so `./test` was run by hand before the merge.

## Open

- The adopting lab installs it from its clone of this repo (its role, root's copy); its board gets it at that
  role's next run, a live change for a session with the owner's eye.

## Next

Next block: none in this lane: `lanex close jobx` once the lab's side is applied on its job runner.
