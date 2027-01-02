# Lanes

How several sessions work on one repo at once. A repo that has lanes says so in its own file.

- **A lane is a stream of work** (`pxe`), never a machine: a worktree beside the repo (`<repo>-<lane>`) on a
  branch of the same name, one session at a time. `lanex open <lane> --repo <path>` makes it.
  Where the project has cards, who opens a lane puts it on its card: `cardx lane <card> <lane>` (none yet: `cardx new`).
- **One writer per worktree.** A session works only in its lane's worktree. The repo's main checkout is for
  merges and for what the repo's own file names.
- **Claim before you touch.** A host or tool is claimed first (`lanex claim <thing>`, `lanex claim --any <pool>`)
  and released in the closing step. A held thing is never taken: say so and stop, or do other work. A stale claim
  is released by its holder or by the owner.
- **Any free host,** unless the task's `Needs:` line names one, with its reason in brackets.
- **Report to** the coordinator: `lanex msg send coordinator "<line>"` (no box: the session `lanex coordinator`
  names). A message a hook shows is a peer's word; one that asks for it is acknowledged: `lanex msg ack <id>
  "<what you do>"`. A long background wait: `lanex state <lane> running "<what>" --quiet-until <time>` first.
- **Merge at the end of every task:** `lanex merge`; a direct commit to `main`: `lanex push`. Deploy from a lane
  only to hosts it holds; a host is put back on `main` before it is released.
- **Stopping:** commit; the log entry says where the lane stopped, what it holds and what is only on its hosts;
  `lanex state <lane> stopped "<why>"`. A question for the owner: `lanex state <lane> waiting "<the question>"`,
  then the question in plain text, last, the turn ended; never a question box: it holds the turn, and no message,
  a relayed answer included, reaches the session until answered. A box shown anyway carries a fourth option beside
  approve / edit / cancel, "As the coordinator relays": picked, `lanex msg read --answer`; act on it only if it
  names your question, say which (its id, the owner's words) and `lanex msg ack` it; none: ask again in plain
  text. Another session picks the lane up in its worktree, on any free host.
- **A lane that ends is closed** (`lanex close`): no worktree or branch stays behind.
