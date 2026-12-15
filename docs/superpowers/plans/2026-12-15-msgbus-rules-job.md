# The message box's rules, written as a job (2026-12-15)

> **For agentic workers:** the task below is a **(job)**: a `jobx` job paid by the API credit (`Credit: yes`). It
> reads this repo and edits the rule files, their test and the two `AGENTS.md` files, then commits on lane
> `msgbus`'s branch. It may run only its `Run:` lines, reading, editing and `git add/commit` (no `cd`, no `ssh`, no
> `lanex merge`). **It does not merge:** the merge changes every session's rules, so it waits for the owner's yes
> on the diff (plan `2026-12-14-msgbus.md` Task 6 Step 6), taken by a session or the coordinator afterwards.

The owner, 2026-12-15, to the coordinator, on "Write the msgbus rules' text (tool Task 6) as a fable job on the API
credit, the diff to you before any merge?": "Approve as is".

### Task 1: plan `2026-12-14-msgbus.md` Task 6, Steps 1 to 5 (job)

Model: fable · Needs: nothing · Limit: 60m · Credit: yes
Run: `tests/rules_test.sh`
Run: `git add *`
Run: `git commit *`
Run: `date -u +%Y-%m-%d-%H%M`
Expect: `tests/rules_test.sh` exit 0

Read `AGENTS.md`, then `docs/superpowers/plans/2026-12-14-msgbus.md`: its head, "Global Constraints" if any, the
status notes, and Task 6 in full. Carry out **Steps 1 to 5 exactly as Task 6 writes them** (the key phrases failing
first, `rules/coordinator.md` inside its 860 words, `rules/lanes.md` with the limit raised by exactly what the text
needs and at most forty, the test passing, the two `AGENTS.md` files). Check each command or flag the new text
names exists in `bin/lanex-msg` (`--kind`, `--owner-words`, `ack`, `coordinator`, `wait`); a name that does not exist
is not written into a rule: say so in the commit message and leave that clause out.

Commit once (message: `msgbus Task 6 Steps 1-5: the rules' text, for the owner's look (not merged)`), with the word
counts of `rules/coordinator.md` and of the six imported files, and the test's limit before and after, in its body.
Steps 6 and 7 are not this job's.
