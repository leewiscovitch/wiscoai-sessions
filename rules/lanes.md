# Lanes

How several sessions work on one repo at once. A repo that has lanes says so in its own file.

- **A lane is a stream of work** (`pxe`, `layout`), never a machine: a worktree beside the repo
  (`<repo>-<lane>`) on a branch of the same name, one session at a time. `lanex open <lane> --repo <path>` makes
  it; `lanex` alone shows every lane, `lanex show <lane>` the why.
- **One writer per worktree.** A session works only in its lane's worktree. The repo's main checkout is for
  merges and for what the repo's own file names.
- **Claim before you touch.** A host or tool is claimed first (`lanex claim <thing>`, `lanex claim --any <pool>`)
  and released in the closing step. A held thing is never taken: say so and stop, or do other work. A stale claim
  is released by its holder or by the owner, who is a lane too.
- **Any free host,** unless the task's `Needs:` line names one, with its reason in brackets.
- **Merge at the end of every task:** `lanex merge` (rebase, the repo's checks, fast-forward, push); a direct
  commit to `main`: `lanex push`. Deploy from a lane only to hosts it holds; a host is put back on `main` before
  it is released.
- **Stopping:** commit; the log entry says where the lane stopped, what it holds and what is only on its hosts;
  `lanex state <lane> stopped "<why>"`. A question for the owner: `lanex state <lane> waiting "<the question>"`.
  Another session picks the lane up in the same worktree, on any free host.
- **A lane that ends is closed** (`lanex close`): no worktree or branch stays behind.
