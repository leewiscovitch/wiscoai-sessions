# The message box's flow fixes: their plan, written as a job (2026-12-16)

> **For agentic workers:** the task below is a **(job)**: a `jobx` job paid by the API credit (`Credit: yes`). It
> reads this repo (and its hooks) and writes **one plan file**, then commits it.
> It may run only its `Run:` lines, reading, editing and `git add/commit` (no `cd`, no `ssh`, no `lanex merge`).
> It changes no rule, tool or hook: the plan it writes does, task by task, after the owner's yes on the plan.

The owner, 2026-12-15 about 21:55 UTC, to the coordinator , on "an 'As the coordinator relays' option in
lane question boxes, a hook that shows unread messages when a box closes, and a firmer no-boxes line in lanes'
first message?": "Approve as is"; item 4 added at 22:00 UTC after the lane's old session took two messages. On
"at 01:00 UTC, a fable plan-writing job on the API credit for the four parts, then its tasks as credit jobs after
your yes on the plan?" (2026-12-16 about 00:40 UTC): "actually I take that back, that's just waiting until the
weekly resets...approved".

What happened (2026-12-15, a lane): a lane session held a question box (AskUserQuestion) open; the coordinator
relayed the owner's answer as a message, which could not reach the session until the box was answered; the coordinator's own
question had missed a fact, so it was withdrawn and replaced; meanwhile the lane's **old, idle** session
was shown the first two by its hook, which marked them read **for the whole lane**, and it then asked to
forward them by `send_message`. The coordinator archives a lane's old session once its successor runs, until the
fix.

### Task 1: the plan for the four fixes (job)

Model: fable · Needs: nothing · Limit: 60m · Credit: yes
Run: `git add *`
Run: `git commit *`
Run: `date -u +%Y-%m-%d-%H%M`

Read `AGENTS.md`, `rules/coordinator.md`, `rules/lanes.md`, `bin/lanex-msg` (how a message is shown, read and
acked; the table's columns), `docs/superpowers/plans/2026-12-14-msgbus.md` (its head and status notes: what was
built and why) and the hooks (`template/msg-hooks-settings.json`, `hook <event>` in `bin/lanex-msg`,
`docs/lanex/msg.md`). Then write `docs/superpowers/plans/2026-12-16-msgbus-flow.md`, the plan for:

1. **"As the coordinator relays"**: a fourth option in every question box a lane shows the owner, beside approve / edit /
   cancel; picked, the lane reads `lanex msg` and acts on the newest `--kind answer` message that carries the
   owner's words (and says which). Where it is written (the coordinator's standard first message, `lanes.md`).
2. **A hook after a question box closes** (PostToolUse on AskUserQuestion, a line in `template/msg-hooks-settings.json`):
   it shows the lane's unread messages, so a relayed answer is in front of the session before it acts on the
   box's answer. Say what Claude Code passes such a hook and how its output reaches the model, from the docs or
   the existing hooks; what it does when the box is answered by a message instead.
3. **A firmer no-question-box line** in the coordinator's standard first message and in `lanes.md`: a lane asks
   in plain text and ends its turn; why (the box holds the turn).
4. **Messages seen per session, not per lane**: a message shown to one session of a lane stays unread for the
   lane's other sessions until one acks it (or: shown marks are per session id). The schema change on `msgbus`
   , its migration and way back, the test first.

Each task carries `Model:`, `Needs:`, `Limit:`, and is marked (job) or (session): code, tests and rule text are
(job) tasks with `Credit: yes` and **do not merge**; the merge of a rule or hook change, and anything that
changes how running sessions behave (the hook's line taken into a host's settings by the adopting project), is a
(session) task after the owner's yes on the diff. Test first; each step with its exact commands and what to
expect. Questions that are the owner's go into "Open for the owner" at the top, each with a recommendation; do not
guess. Keep the rules' word limits (`tests/rules_test.sh`).

Commit only that plan file (message: `msgbus flow: the plan for the four fixes, written as a job`).
