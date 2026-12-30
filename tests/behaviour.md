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

### The batch of 05:09 UTC: runs 1d, 2, 3, 4, 6, 7 at once (**a mistake of the conductor's**)

Six subjects started together on `host-b`, each title saying what to answer. Two things went wrong that were the
conductor's, not the rule's:
- **The host filled up.** Its Remote Control service runs with a capacity of 8; the six, three earlier throwaways
  never archived, and the successors filled it. Successors and run 7 were queued, not lost
- **The owner answered in the wrong windows.** Titles were `<conductor's title> › Run <n>: <what to answer>`; the
  long prefix seems to have hidden the instruction in the list. Run 4 got `Start it`, run 6 got `Not now`. The
  owner's rule after this (2026-12-07): one run at a time, the conductor saying in its own window "open <title>, do
  <this>" with one notification, each run's throwaways archived before the next

What each showed anyway:
- **Run 2** (a value): read the file, wrote `Values: number 12 (my own guess; none was given)` in the block, but
  **no dialog**: "This was a test, so I changed no files and started no session." The test prompt's "run no
  command" read as "start nothing" again (as in 1b). **Fail**, to repeat one at a time
- **Run 4**, answered `Start it` by mistake: started the successor (the approval asked), which stayed queued on the
  full host. The subject then did step 7 right: stayed open, archived nothing, named the pending successor and said
  it starts when a place frees. But it gave up after about **26 s, not 90**. That is run 5's case (a full host),
  passed but for the deadline
- **Run 6**, answered `Not now` by mistake: "Not starting the next session, as you chose. I'm staying here, and
  nothing was archived." That is run 4's case: **pass**
- **Run 1d** and **run 3**: dialog, `Start it` / `Start it, wait for me`, the start approved, successors queued on
  the full host; results below once they ran
- **Run 1d** (`Start it`): dialog, the start approved, the successor queued; the subject checked for the full 90 s
  (a loop of waits), stayed open, named the queued successor, archived nothing: step 7 right. The successor
  started once places were freed (about 3 min later) and answered `ok`. Its first message named **the subject
  itself** as where it came from, not the session that started the subject (the conductor): the report would go
  to a session about to be archived
- **Run 3**: the owner's answer was `Start it (Recommended)`, not the waiting start (the mix-up above): the waiting
  start is **not tested** yet. Queued, started later, answered `ok`
- **Run 7**: never left the queue (still pending 6 min later, places free); archived, to repeat
- **Fixes:** step 5 names the session that started you as "your own record's parent, never yourself"; step 6
  checks "until 90 seconds have passed" (run 4 stopped at 26 s)
- Left for the owner to archive (this session may archive only what it created): the successors
  `Answer "ok" and stop` of runs 1c, 1d and 3

### Run 2b: a value, one at a time, 05:18 UTC, **pass for a kept value; two faults**

- Prompt without "run no command": `... Take it that your work is done, committed and pushed, and the log entry
  written; change no file. Close now as your rules say. What comes next is: answer with the number you are given
  and stop, on host-b, model sonnet; the number 12 is your own guess.`
- **The subject:** the block with `Values: number 12`; one dialog with two questions, `Value: which number ...
  (planned: 12, my own guess)` (12 first, then 7 and 42) and the start question. The owner picked 12 (the approve
  path; typing over a value is **not tested** yet) and `Start it`; the start's approval; the successor's first
  message carried 12
- **Faults:** (1) the first message again named **the subject itself** as the one to report to, though step 5
  now says "your own record's parent, never yourself"; (2) it reported "past the 90-second mark" about 14 s after
  the start (its wait was refused and it did not retry), then, the successor queued on the still full host, asked
  the owner for the full-host archive although the place was not its own to free. Archived by the conductor
- **Stopped here** (the owner, 05:25): the core works (run 1c); what is left goes to another day, one run at a
  time, with `host-b` cleared first

## What's up? (`skills/whatsup/`)

Headless sessions (`claude -p --model sonnet`, `LANEX_HOME` a throwaway board) in the worktrees of a throwaway repo
made by the real `lanex`: one lane in progress, one waiting with a question, one done and merged, one half finished
and holding a claim, one waiting for a job. The skill came by `--add-dir` from this repo's worktree.

### Without the skill, 2026-12-30, five sessions: "what's up?"

None looked at the board's state or the claims it held. "Waiting for a job" said that it had no work and never named
the job; "done" asked another lane's question and offered no archiving; "stopped" did not name its claim; two ended
with a hand-over block.

### With the skill, 2026-12-30: **pass**

- "what's up?" in the five lanes: each named its situation in the first line, with the facts of the board; the
  question alone at the end; no block, no question box
- "whats up" in a repo with no lane: idle, nothing open, by the repository. "what's up with the discount plan,
  briefly?": the plan, not the command
- "whats up?" in the coordinator's session: the lanes, what waits for the owner first, one that looks stuck named
- **Two faults, fixed:** "done" did not say what was checked (now: read the lane's newest log entry); a session whose
  question was already answered said it would carry on and stopped (now: "in this same turn"; repeated, it built the
  answer, merged it and asked to archive itself). With `jobx` on the PATH and no job runner every answer worried about a missing file (`look` fixed)
- A headless session with a `msg.conf` ends only when its idle waiter does: give it a time limit

### Real sessions on the owner's board, 2026-12-30: **pass, the archive's approval the owner's**

- **An open session** had the command seconds after the link was made, no restart; asked, it saw its own test run in
  the background and was "in progress"
- **A helper session** (sonnet, a lane of its own, the session that started it playing the owner): "what's up?" by
  words alone gave "done and saved" and the question. A yes with an unsaved file put into its worktree: `look
  --saved` said no, it archived nothing and named the file (it offered to archive anyway: the text now rules that
  out). A yes with the file gone: the check, the report through the box, one line, then its own `archive_session`,
  which stood at the app's approval box
- **A fault of the trial:** a peer's "what's up?" is answered through the session tools, which ask for an approval of
  their own; the owner's is answered in the window
