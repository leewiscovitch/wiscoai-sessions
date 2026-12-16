# 2026-12-16 · lane jobx-ask · `jobx ask`: a question as a small read-only job

Model: opus, a session (the owner's lab plan for the API credit, Task 9; his yes to the coordinator's overnight
lineup, 2026-12-16 about 04:12 UTC: "Approve as is"). Commit `c8bf98b`.

## What was built

- `jobx ask "<what>" [--model] [--credit|--plan] [--repo] [--no-wait]` (`bin/jobx`; its head, "An ask"): one claude
  job of kind `ask`, not held, in `<repo>-ask` detached at `origin/main` (under a lock, only on jobx's own detached
  worktree, cleaned of what an ask may not leave), `dontAsk`, 30 turns, 10 minutes, $1 / $3 / $5; on the credit with
  the ledger's tool `ask`; the answer in `result.json`, `show`, `history` and the hook `answer` (`ask-fail` when it
  fails). On a terminal it waits by the queue's state; Ctrl-C leaves the job.
- 37 tests (29 first, seen failing; 8 for the review), `tests/jobx_test.py`.

## The review (a fable subagent, cold)

- **Must-fix, fixed:** `git log|show|diff --output=<file>` writes a file, and the text deny was passed by `echo
  --output=x | xargs git log` (Claude Code strips `xargs` before matching an allow line, by its documentation). Now
  no `git ... *` allow line (Claude Code's own read-only git forms), `xargs` denied; `ask_allow` lines refuse an
  assignment and the stripped words.
- **Fixed too:** the place's owner check, ignored files cleaned, the ask's git with no hooks/fsmonitor/external
  diff, the plan judged at submit, the wait by state, a 4000-character question, terminal escapes.
- **Left, the owner's choice:** an OS read-only wall (his yes: a task of the lab's plan before daily use), and a
  real `claude -p` canary run first in the lab's next task. An ask reads what the job user reads.

## The checks

- `./test`: exit 0 (every test file `pass`: jobx, the lanex tests, the Go ones, rules, no lab value).

## Next

The lab's plan Task 10 (its role, the canaries, three asks). The lane holds nothing; nothing is only on a host.
