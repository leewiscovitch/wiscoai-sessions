# jobx: a new file under a task's own output is not a dirty worktree

Lane postgres of the owner's lab repo, opus; with the coordinator's go (it restarts the stopped job with the
owner's words, nothing having run).

## Done

- `Runner.place`: before a job, the worktree is dirty for any change but a new (untracked) file under the task's
  own `Touches: file` paths; `--untracked-files=all`, so a new folder is judged file by file; the refusal names
  only what is left. Why: a chain's test step leaves its result there for the next step to commit; that commit step
  was refused ("dirty; nothing begun") with the very file it was to commit (a chain on 2026-12-14, its second task's
  commit job). Test `test_run_a_new_file_of_the_tasks_own_output_is_not_dirty` (fails on the old code); `./test`
  exit 0.

## Findings

- A job of a begun segment refused at `place` (dirty, no origin) leaves the segment `begun` in `lanex-chain`, not
  stopped: `jobx answer <job>` then calls `lanex-chain answer` and is refused ("Task <n> is not stopped: nothing to
  answer"; seen 2026-12-14 by jobx-credit too, and here). The way on is `lanex-chain stop <n> "<why>" --lane <l>`
  first, then `jobx answer`. Worth a fix: a refusal before the gate of a begun segment stops it.

## Next

The lab's role copies `bin/jobx` to its job runner.
