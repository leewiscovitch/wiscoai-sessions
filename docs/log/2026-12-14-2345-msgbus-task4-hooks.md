# 2026-12-14 · lane msgbus · the message box: Task 4, the showing hooks

Model: opus, in the session of Task 3 on the coordinator's word. Code and tests only: no host changed, no hook
installed in any settings, no database but the tests' throwaway cluster.

## Done

- **`lanex-msg hook <event>`** for `SessionStart`, `CwdChanged`, `UserPromptSubmit`, `PostToolUse`,
  `PostToolUseFailure`, `Stop`, as the plan's table says: at a tool call only with the flag (no flag: no `psql`,
  no connection); prints before it commits (shown twice at worst, never marked and lost); the `psql` killed
  0.85 s after the process's own start; `inbox/.down` backs the tool-call hooks off a dead box for 60 s; silent in a job,
  for a subagent, with no `msg.conf`, outside `lanes=`; never exit 2, never stderr, failures in `msg.log`.
- **`template/msg-hooks-settings.json`:** the six events, no matcher, `timeout` 5.
- **The time of one call** with no flag: **73 ms** mean (100 runs, median 70, at most 99), under the 100 ms mark.
- **Tests:** 31 hook tests and one for `read` (78 in the file, about 2 min), each seen failing first.
- **The reviewer** (a fresh subagent) found a real bug: a message holding U+2028, U+2029 or U+0085 jammed its
  lane, since Task 2 (`str.splitlines()` on PostgreSQL's JSON). Fixed, with four smaller findings; two answered
  in the docs. All in the plan's status notes (Task 4).
- **Docs:** `docs/lanex/msg.md` "the hooks", a pointer in `docs/lanex/hooks.md`, `AGENTS.md`, the tool's head.

## Next

Task 5 here waits for the adopting project's Task 2 (the hooks seen working on every lane), which needs its Task
1 (the database, the files on the hosts). That project's plan is still the hand-over file on the main host; its
first session commits it. Installing the hooks is the project's step, not this lane's.

Next block: the lab's msgbus plan, project Task 1 (commit the plan from its hand-over file, the database and the files), in a new lab lane, model opus; then Task 5 of plan 2026-12-14-msgbus.md in lane msgbus, model opus.
