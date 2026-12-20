# 2026-12-20 · lane msg-cwd-bind · a lane's worktree visited binds no session

Model: opus. Started by the coordinator (the owner, about 23:30 UTC: "let's do what we need on wiscoai-sessions now
as well").

## Done

- The fault (2026-12-20 23:10 UTC): a session of another repository, no lane, `cd`'d into a stopped lane's worktree
  to read; `hook CwdChanged` wrote `sessions/<id>` `lane=<that lane>`, the binding stuck after it left, and its
  `lanex msg send coordinator` went out as that lane (two messages). Fixed by hand at the time
- `bin/lanex-msg` `bind_session`: `sessions/<id>` keeps `start=` (the first `SessionStart`'s `cwd`) beside
  `lane=`; a binding is never overwritten (a bound session visiting another lane's worktree stays its own);
  `CwdChanged` binds an unbound session only when its start folder is outside any git work tree. Every lane session
  the coordinator started so far began in the hosts' session folder (no repository) and `cd`'d in as its first
  step: still bound, also after it steps out. A file without `start=` (sessions running before this) binds as before
- Four tests (`TestHooks`: the coordinator's case, the visit, a bound session visiting another worktree,
  `LANEX_LANE`); the contract `docs/lanex/msg.md` "Binding a session" and the hooks' table, the script's head
- Left as is, written in the contract: an unbound session started outside any repository that visits a worktree
  first is still bound to it (a hook cannot tell it from a lane's session)

## Next

Nothing planned. Hosts get it through their clone; no restart.

Next block: none planned in lane msg-cwd-bind (closed), model sonnet.
