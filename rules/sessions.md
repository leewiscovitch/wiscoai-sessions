# Sessions

How work carries over between sessions: the log, the commits, one writer per worktree.

- **Read the log first.** The project's log (`docs/log.md` unless the project says otherwise) is a running log of
  what was done and what's next. **Read its newest three entries first in every new session** (not the whole
  file: it is long and only grows); search the rest (`grep`) when something older is needed. No log yet: the
  session's closing entry creates it. A project may keep the log as one file per entry in `docs/log/`
  (`lanex log <slug>` names the file): then the newest three are the last three names, and a new entry is a new
  file.
- **Then your card,** where the project keeps its open work as cards (its own file says so): `cardx show <id>`,
  `cardx take <id>`, `cardx next --lane <lane>` for its next item; without items, the card's `Next:` line and its
  plan. At the end `cardx done`, or `cardx ready <card> --next "<what, on which model>"`.
- **The repo is the memory** for the work: sessions and agents share nothing else about it (the memory notes,
  `memory.md`, are only for how the owner works). Every work session ends with changes committed and pushed, a
  short entry at the top of the log (done / next), and the docs updated to match. A finding goes into the
  repo when found, not at the end.
- **Fresh sessions over long ones.** Start a new session per task; the repo and the log carry the context.
  A session working on one task of a plan reads that task and the plan's status notes, not the whole plan; of the
  big docs, the section it needs.
- **One writer per worktree.** In a repo with lanes (`lanes.md`), a session works in its lane's worktree;
  elsewhere every host has its own clone: pull first, commit and push before another one starts.
- **Before every commit**, `git diff --stat`: only the files you meant to touch. Keep commits small and about
  one thing; say what and why in the message.

## Never

- Rewrite or truncate the log: add a new entry at the top, keep the history
- Force-push, or rewrite git history
