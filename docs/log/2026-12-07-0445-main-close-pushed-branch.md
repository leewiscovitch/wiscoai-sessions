## 2026-12-07: `lanex close` and a lane branch a session pushed

From the owner's admin host, model opus, the coordinator of the first lanes (lanes plan Task 9).

- **Found:** a session had pushed its lane branch; `merge` rebases, so the local branch then tracked an
  `origin/<lane>` it was not merged into, and `close` died at `git branch -d` (worktree gone, branch and lane file
  left). The remote branch stayed behind too
- **Fix:** `close` reads `origin/<lane>` when it exists and refuses while `git cherry` shows a commit of it missing
  from `main`; otherwise it deletes the local branch with `-D` (its own "nothing unmerged" check already ran) and
  the remote one. Tests `close_pushed_branch`, `close_pushed_unmerged`
- `./test` passes; `shellcheck` clean

Next: the lanes plan's Task 9 goes on in the project's own session.
