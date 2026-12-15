# 2026-12-15 · lane msgbus · the message box: Task 6 Steps 1 to 5, the rules' text (not merged)

Model: fable, as a job on the queue paid by the API credit (plan
`docs/superpowers/plans/2026-12-15-msgbus-rules-job.md` Task 1; the owner, 2026-12-15, to the coordinator:
"Approve as is"). Text, a test and docs only. **Nothing is merged:** the merge changes every session's rules and
waits for the owner's yes on the diff (plan `2026-12-14-msgbus.md` Task 6 Step 6).

## Done

- **Step 1, the key phrases, seen failing first** (six misses): `rules/coordinator.md` holds `lanex msg send`,
  `--owner-words`, `nudge` and no longer ``after `interrupt_session` `` (a new check that the words are gone);
  `rules/lanes.md` holds `lanex msg send coordinator` and `lanex msg ack`.
- **Step 2, `rules/coordinator.md`: 860 words before, 860 after;** the limit is not raised. The new coordinator
  also runs `lanex msg coordinator`; the owner's answer is relayed by `lanex msg send <lane> --kind answer
  --owner-words "<his words>"` (only if said to you: Task 0's note on who writes that flag); a lane is answered
  by `lanex msg send`; `QUIET` ends in one `lanex msg send` or the owner; "Messages to lanes" names the box,
  `--urgency later`, the nudge on `UNREAD`, `interrupt_session` for safety only with a message first, and
  `send_message` when the box is down. **Taken out to fit:** the watch's lines' explanations in "Reports" (what
  wakes the coordinator, what `PENDING` and `FULL` mean, how a handled `PENDING` or `QUIET` changes the board),
  now in `bin/lanex-watch`'s head ("What the coordinator does with a line"); and, from the plan's meaning, `next`
  (the default urgency), "(exit 3)" after "box down", and "in a line" after the reason.
- **Step 3, `rules/lanes.md`: 276 words before, 308 after.** The six imported files: 1,621 before, **1,653 after**
  (`sessions.md` 317, `handover.md` 330, `models.md` 195, `working.md` 330, `memory.md` 173, `lanes.md` 308).
  **The test's limit: 1625 before, 1653 after** (raised by 28, exactly what the text needs; its comment says why).
- **Step 4:** `tests/rules_test.sh` exits 0 (`OK: the rule files hold (1653 words)`).
- **Step 5:** `AGENTS.md` (the limit's two mentions, the box's bullet: who uses it by which rule, the hooks, the
  watcher, the watch's lines). `template/AGENTS.md` is unchanged: it does not name how lanes report.

## Calls made

- **Every name the text uses is in `bin/lanex-msg`:** `send`, `--kind` (`answer` is one of `KINDS`), `--urgency`
  (`later` is one of `URGENCIES`), `--owner-words`, `ack`, `coordinator`, `wait`. No clause was left out for a
  missing name.
- **The `lanex msg wait` clause is not in `rules/lanes.md`:** the plan adds it only "with Task 5's background
  form", and Task 5 took `asyncRewake` (the hook `Stop-wait` starts the waiter; no session starts it by hand).
- **Who writes `--owner-words`** stands in `rules/coordinator.md` only (four words). The lanes read `lanes.md`, not
  that file: one more clause there (about nine words, the limit then 1662, still inside the forty) is the owner's
  to ask for at his look.
- **`./test` was not run:** this job may run `tests/rules_test.sh` only. The session that takes Step 6 runs it
  before the merge (`bin/lanex-watch` changed in its head's comments only).

## Next

Step 6: the diff of the two rule files (`git diff main -- rules/`) and the new limit (1653) to the owner, approve
/ edit / cancel; on his yes `./test`, the commit, `lanex merge`. Then Step 7's log entry.

Next block: the msgbus plan's Task 6, Steps 6 and 7 (the rules' diff to the owner, the merge on his yes), in lane msgbus, model fable.
