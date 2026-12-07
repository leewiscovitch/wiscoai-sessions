# Starting the next session

For a session whose tools start sessions and ask the owner in a dialog (look). Without both, end
with the block, saying nothing of this. Read it all first.

1. **Nothing open first.** Work committed and pushed, log entry written, closing message ends with its
   block. With lanes also: `lanex merge` when the task is done, claims the next task does not need released, a
   lane that ends closed (the line then names the next lane, or none).
2. **Values.** A real choice or your own guess (an address, a size) goes on a line of its own in the block:
   `Values: IP 10.0.0.12 · run length 10 minutes`. At most three; with more, say so and recommend the waiting
   start. Fixed by the plan: no value.
3. **The dialog**, right after the closing message, with three ways out: approve, edit, cancel. A question per
   value: the planned value first, one or two real suggestions; open to typing over. Last the start
   question: the `Next` line, `Start it`, `Start it, wait for me`, `Not now`. With lanes, read the board first: a
   thing the next task's `Needs:` names that another lane holds is said there, `Not now` recommended; never taken.
   With the dialog, one notification: `<your title>: start the next session?`
4. **The answer.** `Not now`: start nothing, archive nothing, stay. Free text that corrects the hand-over: fold
   it in, then start. Free text that asks, is unclear, or moves the task where its plan says it cannot run: answer
   it, start nothing.
5. **Start** at the place and on the model the line names; with lanes the place is the host of the lane's worktree
   (`lanex show <lane>`), and first `lanex state <lane> stopped "handed over: <the Next line>"`. The first message:
   the hand-over text with the chosen values, for a stranger; with lanes the worktree, the
   claims it holds, and `lanex state <lane> running` as its first act. Name the session that started you (your own
   record's parent, never yourself), if any, as the one the successor reports to. Waiting start, add: "Read in, say in a few lines what you will do, set the lane
   `waiting`, change nothing until the owner has spoken." Title: the task. No matching environment, or
   several: a failure.
6. **Check**, until 90 seconds have passed: the new session is connected, its first turn ran on the model asked for. From
   then on write nothing in the worktree.
7. **A failure** (no such place, not up in time, wrong model): say what you saw, stay open, archive nothing of
   your own but a successor that never started. One still pending waits for a free place there:
   say so: it starts when the owner frees a place. To your own place while it is full you may
   archive first, unchecked (the owner: "yes, that is fine").
8. **The end**, in this order: write one line naming the successor; send it to whoever started you, if a session
   did; say the archive's approval follows (the start had one). Then archive your own session: that call
   does not return; nothing after it is seen.

## Never

- Start a session the owner did not answer for
- Archive yourself before the check passed (but step 7's full place), or with anything unpushed
- Offer the dialog in place of the block
