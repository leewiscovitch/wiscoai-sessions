# jobx: a task's own output folder is no longer pinned

Lane postgres of the owner's lab repo, opus. The owner's yes (relayed by the coordinator): "Approve as is".

## Done

- `pinned_paths` leaves out a path a `Touches: file` line names (or one under it) from what the `Allowed:`/`Run:`
  lines name; `pinned_always` still pins it. Why: a chain whose tasks each run `git add <results folder> && git
  commit` pinned that folder, so the first result committed stopped every later task at step 0 ("the chain changed
  since it was approved"); left uncommitted, the next run refused the dirty worktree. Found reading a stopped chain,
  before any later task ran.
- Test `test_review_a_tasks_own_output_is_not_pinned` (fails on the old code). `./test` exit 0.

## Next

The lab's role copies `bin/jobx` to its job runner; the chain there is resubmitted after it.
