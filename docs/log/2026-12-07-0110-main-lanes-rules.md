# 2026-12-07: the rules for lanes, the template; the hand-over start lined up

Lanes plan, Task 6; model fable. First the hand-over start (designed 2026-11-26 in the older rules repo) lined up
with lanes, so `rules/handover.md` is changed for lanes once.

- **`rules/lanes.md`** (new, the plan's text, 277 words): what a lane is, one writer per worktree, claim before
  you touch, any free host, merge at the end of every task, stopping, closing
- **`rules/sessions.md`**: "One writer per worktree" (a lane's worktree, or each host's clone where there are no
  lanes); the log may be one file per entry in `docs/log/`. **`rules/handover.md`**: the line names the lane, a
  host only when `Needs:` does. **`rules/models.md`**: in a repo with lanes every task carries `Needs:`
- **`template/`**: `AGENTS.md` (a skeleton with `<...>` places: where things are, "This repo has lanes", the log in
  `docs/log/`, `Model:` and `Needs:`), `docs/log/.gitkeep`, `.lanex/check` (`exec ./test`). The project brings
  its own `./test`
- **`tests/rules_test.sh`**: six rule files, the template's three files (the check executable, nothing of one
  project in them), the new key phrases; the limit is 1575 words (the files hold 1562: 1175 before, 277 for
  `lanes.md`, 110 for the lanes' lines in the other three). Seen failing first, then passing
- **The hand-over start moved here**: its design, plan and notes are in `docs/superpowers/` with neutral names
  (`host-a`, `host-b`, "the owner"). The design's new last section, **"Lined up with lanes"**: the line names
  the lane and the place is the host of its worktree; claims belong to the lane and pass on; the lane's state
  (`stopped "handed over: ..."`, then `running` or `waiting`) shows where a hand-over is; one more live run, in a
  lane. **Its bullet is not in `rules/handover.md`**: the approved plan puts it in on the day of the live runs;
  its place and text are fixed. Every call in that section is the session's and waits for the owner's yes
- `README.md` (the sixth import, the template, lanes in "What your project's own file must say"), `AGENTS.md`
- `./test` passes; `shellcheck` is clean

Next: the lanes plan's Task 7 (the hosts switch to this repo), in a fresh session on the main host, model as its
`Model:` line says. Open for the owner, no hurry: a yes or changes to the design's "Lined up with lanes" before the
hand-over start's Tasks 3 and 4.
