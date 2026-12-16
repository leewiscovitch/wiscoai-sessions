# 2026-12-16 · lane msgbus · the message box's flow: the plan for the four fixes, written (nothing built)

Model: fable, as a job on the queue paid by the API credit (plan
`docs/superpowers/plans/2026-12-16-msgbus-flow-plan-job.md` Task 1; the owner's words are in that plan's head).
One plan file, read-only otherwise. **Nothing is merged, nothing is submitted:** the plan and its six questions
go to the owner first.

## Done

- **`docs/superpowers/plans/2026-12-16-msgbus-flow.md`** (commit 85f8e51): five tasks.
  - Task 1 (job, opus, 90m): a mark per session, schema 2 (a table `message_seen` beside the row's first
    showing), "new to a session" in `read` and the hooks, the tests first
  - Task 2 (job, opus, 90m, after 1): `hook PostToolUse-ask` and its two lines in
    `template/msg-hooks-settings.json` (`"matcher": "AskUserQuestion"`, on `PostToolUse` and
    `PostToolUseFailure`), `lanex msg read --answer`
  - Task 3 (job, fable, 60m, after 2): the rules' text (`rules/lanes.md` "Stopping", the coordinator's standard
    first message and relay), their key phrases, the limit
  - Task 4 (session, opus): the owner's two looks (the rules' diff, the tool), the live box to schema 2 before
    the merge, `./test`, `lanex merge`
  - Task 5 (session, fable): the hook tried on a live session with the owner at three boxes, the record in
    `docs/lanex/hooks.md`, the settings' lines handed to the adopting project

## Found on the way (each is in the plan)

- **`PostToolUse` already fires after `AskUserQuestion`:** the template's line has no matcher. It did not help on
  2026-12-15 because the old session's showing had marked the messages for the whole lane, and because that
  handler looks at the flag first and shows only `next`. So the new lines call a handler of their own that asks
  the database whatever the flag says; both run at a box's end, the row lock gives a message to one.
- **Items 1 and 3 pull apart** (a fourth option in every box; never a box): the plan's question 1.
- **Nothing can show a shown message in full today** (`list` cuts at 60 characters, no owner's words), so "act on
  the newest answer" needs a command: `read --answer` (Task 2). **The newest answer can be an old one:** question
  2 (only one not acknowledged that names the question; acknowledged once acted on).
- **Per-session marks need an end,** or a lane's every later session is shown its whole history: question 3 (24
  hours from the first showing).
- **Both word limits are full** (`coordinator.md` 860 of 860, the six files 1,653 of 1,653): question 4.
- **The flag stays the lane's:** a message another session took reaches a working session at its turn's end or a
  box's end, not at its next tool call. Said in the plan ("Calls made", "Not in this plan").
- **Not seen, only read:** that a `PostToolUse` hook's text after `AskUserQuestion` stands before the model's
  next step (seen for `Bash`, T1 of 2026-12-14), and which event a dismissed box fires (not documented). Task 5
  tries both.

## Checks

The job's task names no `Start:`, `Expect:` or `Judge:` line. Run by hand: the plan holds no lab value (`grep
-nE` of the test's pattern: no line); the commit holds the plan file only (`git diff --cached --stat`: one file,
482 lines). No test was run: the task's `Run:` lines name none, and no rule, tool or test changed.

## Next

The plan to the owner, with its six questions (approve / edit / cancel each); his answers quoted into the plan's
"Status notes" and the plan merged; then Task 1 submitted as a job.

```
Next: the msgbus flow plan (docs/superpowers/plans/2026-12-16-msgbus-flow.md) and its six questions to the owner, by the coordinator; on his yes Task 1 as a job (model opus, the API credit), in lane msgbus.
```
