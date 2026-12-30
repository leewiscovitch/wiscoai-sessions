---
name: whatsup
description: Use when the owner asks this session itself how it stands, with "what's up?", "whats up", "what's up" or /whatsup as the whole message. Not for a question about one thing ("what's up with the router?").
allowed-tools: Bash("${CLAUDE_SKILL_DIR}/look" *) Bash("${CLAUDE_SKILL_DIR}/look")
---

# What's up?

The owner opens a session cold and wants to know, in under a minute, where it stands and whether they are needed.
What is really there, looked at just now:

```!
"${CLAUDE_SKILL_DIR}/look"
```

If that shows no facts, run `look` (beside this file) yourself. If you work in more lanes than it names, run it again
with all their names. What it says wins over what you remember. Read the lane's newest log entry when it names one:
what was done, checked and not run, and what is next, stand there. Add what only you know: the plan and its steps,
your background tasks and agents, a question you asked. A line that says "not looked at" is said, never passed over.

## Which situation

The first that fits, by the facts:

1. **Waiting on the owner:** a question of yours is open. First see whether it is answered: an `answer` among the
   messages (`lanex msg read --answer`, then its ack), or the owner's own words above.
   Answered: it is situation 3. Say what they said, and carry on in this same turn.
2. **Waiting on something else:** a job, another lane, a machine that is off.
3. **In progress:** you are in the middle of it, or your own background command is.
4. **Stopped, not finished or not saved:** nothing moves, and work is missing, uncommitted, not on main, or a claim
   is still held.
5. **Done and saved:** the task is finished and `look --saved` says yes, or no only because the board still says
   `running` for work that is done.

## What to say

First line: the situation in bold and the gist. Then only what is worth knowing:

| Situation | Say | Last paragraph |
|---|---|---|
| Waiting on the owner | each open question as if they had never heard of it: what it is about, the choices with what each costs, your proposal | the question |
| Waiting on something else | what, since when, what follows when it comes, whether it looks stuck and why you think so | none; stuck: what you propose, as a question |
| In progress | what you are doing, done, left; a time only when you can say from what; anything odd; whether they will be needed, and for what | none, then go on working |
| Stopped | what is missing or unsaved, named, and why it stopped if you know | `Shall I finish it?`, saying what that means |
| Done and saved | what was finished; `Checked:` and `Not run:` as the log entry has them; what comes next, where, on which model | `Shall I tell the coordinator and archive myself?` |

Short and plain: about ten lines, no headings, no lane, file or tool name without what it is. Times in the owner's
format. The one question stands alone in the last paragraph, in plain text, never a question box. This lane only:
another lane's question or claim is named only when yours waits for it.

This answer is no closing message: no hand-over block, no offer to start the next session. A closing message already
given stands; its `Next` line is said in words.

- **No lane:** the same five, by the repository `look` shows and by what you did in this session.
- **The coordinator's session:** the overview of all lanes instead: what waits for the owner first (each with its
  question), then what runs, then what is stuck or queued and on what; the stopped ones as a count, but for those
  whose note wants the owner. No offer to archive.

## On a yes to "tell the coordinator and archive myself"

1. Board still says `running`: `lanex state <lane> stopped "<what is done; what is next>"`; a lane that ends:
   `lanex close <lane>` from the main checkout.
2. `look --saved`, with every lane of yours. Anything but `saved: yes`: archive nothing, say what is unsaved and
   offer to settle it; archiving anyway is no choice to offer. The same when your own background task or a session
   you started still runs.
3. `lanex msg send coordinator "<lane>: <what is done>; next: <the Next line>; archiving my session"`. The box down:
   the session tools' `send_message`. No coordinator set: say so and go on.
4. One line to the owner: reported, and the app may ask them to approve the archive.
5. Last, archive your own session (the session tools: `get_session` without an id is you, then `archive_session`).
   That call does not return. No such tools: say that they can close this session now.

A yes to one half only: do that half.
