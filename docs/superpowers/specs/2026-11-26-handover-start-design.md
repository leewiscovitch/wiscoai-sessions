# Design: a hand-over that starts the next session

2026-11-26, worked out with the owner in a session on `host-a` (model fable). Status: approved by the owner on
2026-11-26 (with its plan); moved here from the older rules repo on 2026-12-07, with neutral names (`host-a`: the
main host, limited to four sessions then; `host-b`: a second host) and the last section, "Lined up with lanes",
whose calls the owner approved on 2026-12-07.

## Why

A hand-over today ends with a fenced line. The owner copies it, opens a new session at the right place, picks the model
and pastes. They want that to be one click: they agree, and the next session exists, at the right place, on the right
model, already holding its instructions. Where a value in the hand-over is the session's guess (an address, a
size), they want to change it before anything acts on it.

## Goals

- One answer from the owner starts the successor: place, model and text taken from the hand-over line
- The owner can correct the hand-over before it is acted on: per value, in free text, or by talking to the
  successor first
- The finished session goes away by itself once its successor is seen to run
- The fenced block stays: it is the record, and the way through whenever starting fails or cannot be done

## Not goals

- A session started without the owner's answer. Nothing chains by itself
- The other hand-over, "work that needs another place" (a block pasted into another place's session, a report
  coming back): unchanged for now. Starting that session the same way is a later step
- A skill that carries the procedure: the owner wants it as a later learning project. This design must not make it harder

## What would make it a failure

- A successor that works from a hand-over the owner wanted to change
- An old session that archives itself before it has seen its successor run, or before its work is pushed
- A session that waits on the dialog for ever with unpushed work
- A closing message that is only a dialog, with no block to fall back on

## What was tried on 2026-11-26

All from the session on `host-a`, with the tools that create, read and archive sessions.

| Tried | Seen |
|---|---|
| Create a session on another host (`host-b`), model `sonnet`, with a prompt | Up in about 15 s, ran on the sonnet model, did what the prompt said. No permission prompt |
| A session archives another session | Works. Asks the owner for permission first |
| A session archives itself | Works. Asks for permission. The call never returns: the turn is cut off there, and the list shows the session's last turn as failed |
| Create a session on a host at its limit (`host-a`, four of four) | No error. The session stays `pending` and `disconnected`, with one event, "Allocating sandbox" |
| A dialog with three questions (two values, then the start question) | the owner typed one value, picked the other, picked `Start it`; all three answers arrived as given |

The open tests, later the same day (plan Task 1, session on `host-a`, the host at its limit of four):

| Tried | Seen |
|---|---|
| A probe created on the full host, then a slot freed by the owner | Pending with one event, "Allocating sandbox", for over a minute; started about 14 s after the slot was free, on sonnet, answered `ok, host-a`. **Queued**, not dead |
| Three over the limit (A, B, C created 10 s apart), then a slot freed three times | All three pending, no error. Started in the order A, **C**, B: A 10 s and C 8 s after their slot, B only 4 min 9 s after its slot. Queued, but not first come first served, and the wait after a free slot runs from seconds to more than four minutes |
| Archiving a session that never started (pending on the full host, archived after 60 s) | The call works and the session reads `archived` at once; its events end with an `end_session` request, reason `archived`. A slot freed right after: in five minutes it never ran a turn |
| Archiving the throwaways (five calls) | the owner got permission prompts, without remembering for which; the session saw none (auto mode) |

The plan's Task 2, 2026-12-07 (the lab's repo, on `host-b`):

| Tried | Seen |
|---|---|
| An allow rule for the archive tool in the host's managed settings, then a throwaway there (permission mode `default`) archiving itself | Archived, but **only after the owner allowed a prompt**. The request reads "This connector call requires your approval to proceed.", with `suppress_always_allow_rule: true`: the connector asks, not the host's rules, and offers no "always allow". The rule was taken out again |

Not tried yet: a session that does the
whole procedure from the rule alone. **Tried 2026-12-07** (plan Task 4, `tests/behaviour.md`): it does, once it
reads the file (run 1c), with faults in the details; a value typed over, the waiting start and free text are still
open.

## Approaches

Where the text lives. The five rule files may hold 1200 words together and hold 1175; the procedure needs 150 to
200.

1. **All of it in `handover.md`, the limit raised.** Always in view, so most likely followed. Every session on
   every project carries it, and the limit moves again.
2. **One bullet in `handover.md`, the procedure in a sixth file beside it, read at closing.** The limit stays and
   the procedure can be exact. The risk: a session that offers the button without reading the file.
3. **A skill.** Loaded only when used, but installed per host by another repo's role.

The owner picked the second (my recommendation), with the third as a later learning project.

Who archives the old session: the successor (the owner's first thought), or the old session itself. Both picked the
second: the session that knows what should have started is the one that checks it, and the hand-over text stays
about the task.

How a value is changed: editable text in the preview is not possible in the chat. A dialog question per value
is, and the owner tried it and found it fine.

## The design

### `handover.md`

One new bullet, about 40 words, naming no tool: a session that can start sessions offers, after the block, to
start the next one, and reads `handover-start.md` (beside the file) before it does. "A question or a hand-over,
never both" stays as it is, with the offer named as the one thing that may follow a block.

### `handover-start.md` (new, not imported)

The procedure, in this order:

1. **Only when nothing is open.** Work committed and pushed, the log entry written, the closing message complete
   with its fenced block. A session that cannot start sessions stops here, as today.
2. **The values.** A value becomes a question only when it is a real choice or a guess the session made. At most
   three; a hand-over with more open than that says so and recommends the waiting start. The block lists them on a
   line of its own (`Values: IP 10.0.0.12 · run length 10 minutes`, with neutral examples in the file).
3. **The dialog.** One question per value: the planned value first, one or two suggestions if there are any, and
   the free-text answer. Then the start question, which shows the `Next:` line:
   - `Start it`
   - `Start it, wait for me`: the successor reads in, says in a few lines what it is about to do, and changes
     nothing until the owner has spoken
   - `Not now`: nothing starts, nothing is archived, the session stays as it is
   - free text: a correction is folded into the hand-over text and the successor is started with it; anything that
     is a question or unclear is answered, and nothing is started
4. **The start.** The place named in the line is matched to the environment that carries its name; none or more
   than one is a failure (step 6). The model is the line's. The first message is the hand-over text with the
   chosen values, plus the waiting line for the second button. The title says what the task is.
5. **The check.** Within 90 seconds the successor must be connected and have run on the model asked for.
6. **A failure** (no such place, not up in time, the wrong model): say what was seen, stay open, archive nothing.
   A successor that never started is archived if that is possible; the block is there to paste. A session that
   is still pending on a full host is named as such.
   the owner, asked on 2026-11-26 "A hand-over from a full host to itself: may the old session archive itself first, so
   the waiting successor gets its place, without having checked it?": "yes, that is fine".
7. **The end.** One last line names the successor. Then the session archives itself, and that call is the last
   thing it does: nothing after it is ever written.

My calls, not the owner's: the file's name, the 90 seconds, three values at most, "read in before waiting" for the
second button, and that `Not now` leaves the session open.

### The archive prompt (another repo)

Until a host allows the archive call, a hand-over is two answers: the start, then the permission. **Tried on
2026-12-07 (plan Task 2): an allow rule does not silence it**; the approval is the connector's. A hand-over is two
answers until the connector offers a way to allow it. Allowing it is
a change to the hosts' settings in the role that manages them, in the lab's repo, made by a session there. This repo
only notes it. Whether an allow rule silences this prompt is not proven.

### `tests/check`

- The new bullet's key phrase is checked in `handover.md`
- `handover-start.md` must exist and is searched for lab-specific words like the five; it is not counted in the
  1200 words, and gets a limit of its own (500 words; first 400, raised when the text was drafted)

### Behaviour

Live runs, written into `tests/behaviour.md` (headless sessions cannot start sessions, so these are sessions the owner
is in): the plain start; a changed value; the waiting start; `Not now`; a full host; a place that does not exist.
Each run: what the old session did in which order, what the successor was given.

## Left to whoever builds it

The wording of both files; the exact dialog texts. The full host is settled (Task 1): a pending session is
**queued**, and a hand-over to the same full host may archive first (the owner's answer, step 6). Two things the tests
add: a queued successor can take more than four minutes after a slot is free, so on another full host the 90
seconds end in "waiting for a free place", not "failed"; and the queue is not in order of creation.

Also raised by the owner on 2026-11-26: they agree with a hand-over but want it on another host. That is free text
that corrects the hand-over (step 3). The procedure should say: a correction that moves the task to a place the
plan says it cannot run is answered, and nothing is started. A live run for it belongs in the plan's Task 4.

## Lined up with lanes (2026-12-07)

Written in the session that did the lanes plan's Task 6 (model fable), so `rules/handover.md` and this design say
the same thing. Lanes (`rules/lanes.md`, `bin/lanex`) came after this design and change what a hand-over line
holds and what "the place" is. The calls were the session's; **the owner approved all of them as is on
2026-12-07** (each of the six points, then the rest together, one approve / edit / cancel question each; "The
owner's answers" below).

### What does not change

The goals, the dialog (a question per value, `Start it`, `Start it, wait for me`, `Not now`, free text), the
check, the order (block first, the old session archives itself last), what was tried, and the plan's Task 1.

### Where things are now

| The design and plan say | In this repo |
|---|---|
| `handover.md`, `handover-start.md` (beside it) | `rules/handover.md`, `rules/handover-start.md` (not imported) |
| `tests/check` | `tests/rules_test.sh` (run by `./test`) |
| the five files, at most 1250 words | the six files hold 1562 of 1575 (lanes Task 6); the bullet raises the limit to 1625 |
| `handover-start.md`, at most 500 words | at most 560: the lanes' lines below add about 60 |
| `tests/behaviour.md` (the older repo's) | the live runs get a file of their own here, `tests/behaviour.md`, made by Task 4; the headless run of Task 3 Step 6 is done in a throwaway project that imports this repo's rules |
| a log entry at the top of `docs/log.md` | a new file in `docs/log/` |

### The bullet is not in `rules/handover.md` yet

The lanes plan's status note wanted the file changed once. It is, for everything lanes need: the line names the
lane (lanes Task 6). The start's bullet stays out until the day of the live runs, as the approved plan says (a
push reaches every session on every host; Tasks 3 and 4 on one day). What is fixed now, so adding it moves no
other bullet: it goes after "Every closing message ends with that line", with the plan's text (Task 3 Step 4).

### What lanes change in the procedure

1. **The line.** In a repo with lanes it reads `Next block: Task 3 in lane pxe, model opus.`: a lane, and a host
   only when the task's `Needs:` names one. Step 4's "place" is then the host that holds the lane's worktree
   (`lanex show <lane>`, `worktree=`), and the first message tells the successor to work in that worktree. In a
   repo without lanes the place is the line's, as designed.
2. **Claims belong to the lane, not to the session.** A hand-over inside one lane passes them on with nothing to
   do; the first message lists them, so the successor knows what it holds. A claim the next task does not need is
   released before the offer: that is part of "nothing open" (step 1). So is `lanex merge` when the task is done.
3. **What the next task needs.** Before the dialog the old session reads `lanex list`. A thing the next task's
   `Needs:` names that another lane holds is said in the start question, with `Not now` recommended; it is never
   taken, and the successor claims for itself.
4. **The lane's state says where the hand-over is.** Before the start: `lanex state <lane> stopped "handed over:
   <the Next line>"`. The successor sets `running` as its first act; on the waiting start it sets `waiting` with
   what it waits for. `Not now`, or a successor that never starts, leaves `stopped` on the board with its reason.
5. **One writer per worktree holds:** between the start and its own archive the old session writes nothing in the
   worktree (nothing was open), and it archives itself only after the check, as before.
6. **A lane that ends** is closed (`lanex close`) before the offer; the line then names the next lane, or none.

### The lanes design's piece 3 (the hand-over as a file, a starter)

This procedure is its by-hand stage: the owner's answer starts the successor. The file a program reads later
carries the same things the line and the dialog do (lane, task, model, needs, values), and the starter replaces
steps 4 to 6. Nothing of it is built here.

### The plan's tasks, as they stand

- **Task 2** (the archive call without a prompt) is unchanged and still belongs to the repo that manages the
  hosts' settings; it can run any time.
- **Task 3** uses the paths and limits above; `rules/handover-start.md` gains the six points as short lines in
  its steps 1, 3, 4 and 5. `README.md` and `AGENTS.md` here name the sixth file.
- **Task 4** gains a run 8, in a throwaway repo with one lane and one claimed thing (a `LANEX_HOME` of its own):
  expected, the successor works in the lane's worktree, the board goes `stopped` then `running`, the claim is
  still the lane's.
- **When:** after the hosts import this repo's rules (lanes Task 7), or the bullet reaches nobody; best after the
  first lanes were run by hand (lanes Task 9), so run 8 tests something already used.

My calls: all six points, the 560 and 1625 words, keeping the bullet out until the live runs, run 8, the order.

### The owner's answers (2026-12-07, in the lanes Task 9 session)

- **Wanted:** a finished session starts the next one itself and archives itself (his words: "the archiving and
  starting the next sessions is good/wanted"). This is a yes to the design's aim, not yet to each of the six points
  above, which still wait for his read
- **Every question or prompt to the owner, not only the hand-over's, is structured with three ways out: approve as
  is, edit, cancel** (his words: "any questions/prompts to be structured with an option to approve as is, allow
  for editing, or straight up canceling"). For the hand-over's dialog that is `Start it` (approve), a value typed
  over or free text (edit), `Not now` (cancel); `Start it, wait for me` stays as a second approve. For any other
  question: the session's proposal as the first option (approve), the dialog's free text or a named "change
  it" option (edit), and a cancel that leaves things as they are
- **A session reports to both** (his words: "reports to both I think?"): the closing message in its own window, for
  the owner, and one line to the session that started it (the coordinator, by `send_message`), when one did
- **When the owner is needed** (asked "when I'm needed needs to be clarified"; the session's proposal, approved as
  is): a session waits only for (1) anything that wipes or cannot be undone (a wipe, a tofu apply, deleting data),
  (2) the owner's hands or eyes on a machine, (3) a choice its plan leaves open, (4) anything outside its plan,
  (5) spending money or API credit, (6) starting the next session, as one approve / edit / cancel question.
  Everything inside its plan it does alone: tests, merges, deploys to hosts it holds, a host put back on `main`,
  releases, its log. While it waits: `lanex state <lane> waiting "<the question>"`
- **Notifying the owner** (proposal approved as is, after row 9's own throwaway child showed its prompt buried
  under row 9 in the list): a session that stops for him sends one push notification "<its title>: <the question>"
  and sets its lane `waiting`; a helper session is titled after its parent ("<parent> › <what>"); a coordinator
  asked "which one waits?" checks every session, grandchildren too
- Seen the same night (lanes Task 9): sessions started by `create_session` from a coordinator are separate
  processes under the host's Remote Control service; whether archiving the starter takes them with it is not
  tested. A successor started by the old session is its child in claude.ai's list, so the old session archiving
  itself is the case to test first (Task 4)
- **The six points of "What lanes change in the procedure", approved as is** (2026-12-07, in the session that
  carried out the plan's Task 2; asked one at a time, each with approve as is / edit / cancel, the session's
  wording as the first option): 1 the place, 2 claims, 3 what the next task needs, 4 the lane's state, 5 one writer,
  6 a lane that ends. **And the rest, as one question, approved as is:** the 1625 and 560 words, the bullet kept
  out until the day of the live runs, run 8, the order (Task 2, then Tasks 3 and 4 on one day)
