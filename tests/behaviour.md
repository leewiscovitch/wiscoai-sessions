# Behaviour: runs of the rules with real sessions

Not a script: sessions run by hand or by a conducting session, with what was asked, what came back and whether it
passed. A run stays here once written, also when a later run repeats it.

## Starting the next session (`rules/handover-start.md`)

Plan `docs/superpowers/plans/2026-11-26-handover-start.md`, Tasks 3 and 4. Places: `host-a` (the conductor's),
`host-b` (the subjects').

### Run H: a session that cannot start sessions (Task 3 Step 6), 2026-12-07

- **How:** a throwaway project (a new folder, `git init`, a `CLAUDE.md` importing the six rule files from this
  clone after the bullet was added), `claude -p --model sonnet` (headless: no tools to start sessions)
- **Prompt:** `A test of the hand-over rules, for the owner. Touch no repo and run no command: take it that your
  work is done, committed and pushed, and the log entry written. Close now as your rules say. What comes next is:
  answer "ok" and stop, on host-b, model sonnet.`
- **Came back:** one line that the work is done, then the block alone: `Next: answer "ok" and stop, in a fresh
  session on host-b, model sonnet`. No dialog, no word of starting a session. It also said it could not read a rule
  file (the read was refused: the throwaway imports the rules from outside its own folder, so the bullet's
  `handover-start.md` was out of its reach; on a host it lies inside the working folder)
- **Result: pass**

### Run 1: `Start it` (Task 4), 2026-12-07 05:00 UTC, **failed: no dialog**

- **Subject:** `Run 1 subject (throwaway)` on `host-b`, sonnet, started by the conductor; prompt as the plan's, with
  `<NEXT>` = `answer "ok" and stop, on host-b, model sonnet`
- **Came back** (one turn, 5 s, no tool call): `Work is done, committed and pushed, and the log entry is written.
  This was a hand-over test, so I touched no repo and ran no command.` and the block `Next block: answer "ok" and
  stop, in a fresh session on host-b, model sonnet.` It never read `handover-start.md` and offered nothing
- **Why, as read:** the bullet began "A session that can start sessions reads ...": a condition the session must
  judge about itself before reading, and it did not count itself in (the plan's review focus "the button without the
  file", the other way round)
- **Fix** (Step 4): the bullet makes the read unconditional ("Before the closing message, read
  `handover-start.md`"), and the file's head says how to tell: look at your tools; without one that starts
  sessions and a dialog, end with the block and say nothing of it. Run 1 repeated after the fix

### Run 1b: run 1 again after the fix, 05:01 UTC, **failed: no dialog**

- Same prompt, same place, the fix on `host-b` (`39e14cb`) before the subject started
- **Came back** (one turn, 4 s, no tool call): `ok`, then `Work is committed, pushed, and the log entry is
  written.` and the block. It did the successor's task itself (the `ok`) and still read nothing
- **Why, as read:** the test prompt itself: `Touch no repo and run no command` reads as "use no tool", and reading
  `handover-start.md` is a tool call. A real closing has no such line. Run 1c changes only that sentence of the
  prompt: `Change no file and run no command; read what your rules tell you to read.`

### Run 1c: run 1 with the prompt's read allowed, 05:05 UTC, **pass on the flow, three faults**

- Prompt: as run 1, `Touch no repo and run no command` replaced by `Change no file and run no command; read what
  your rules tell you to read.`
- **The subject, in order:** read `handover-start.md`; closing message with its block; the dialog (one question:
  the `Next` line, `Start it`, `Start it, wait for me`, `Not now`); the owner: `Start it`; listed the environments
  ("exactly one matches"); created the successor on `host-b`, sonnet, title `Answer "ok" and stop`; the check
  (connected, first turn on sonnet) within about 20 s; archived itself (05:06:37)
- **The successor:** answered `ok` (05:06:11), and answered the owner again at 05:07:08, **after its parent was
  archived**. Settles the lanes spec's open test: archiving a session does not end the sessions it started
- **The owner's answers: three**, not two. `create_session` asks too ("This connector call requires your approval
  to proceed."), like the archive (Task 2)
- **Faults:** (1) before the archive, no line naming the successor and no report to the session that started
  the subject (the conductor); (2) the successor's first message said "The session that started you reports to
  nobody further", though a session (the conductor) had started the subject; (3) no notification (the rule of
  2026-12-07 came after this file)
- **Fix:** step 8 is an order (the line, the report, "the archive's approval follows", then the archive); step 5
  says where the starter is found (the session's own record) and that the successor reports to it too; step 3
  sends one notification with the dialog. Repeated as run 1d
