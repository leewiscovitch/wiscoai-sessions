# 2026-12-16 · lane msgbus · the message box's flow, Task 3: the question's rules, for the owner's look, not merged

Model: fable, as a job on the queue paid by the API credit (plan `docs/superpowers/plans/2026-12-16-msgbus-flow.md`
Task 3). Commit `19f2aaf`. The owner's answers in the plan's "Status notes" ("Approve as is", all six as
recommended) were read: none edits this task's text. `read --answer` and `ack` are both in `bin/lanex-msg`'s
`USAGE`.

## The bullets as they now read, whole

`rules/lanes.md`, "Stopping":

```markdown
- **Stopping:** commit; the log entry says where the lane stopped, what it holds and what is only on its hosts;
  `lanex state <lane> stopped "<why>"`. A question for the owner: `lanex state <lane> waiting "<the question>"`,
  then the question in plain text, last, the turn ended; never a question box: it holds the turn, and no message,
  a relayed answer included, reaches the session until answered. A box shown anyway carries a fourth option beside
  approve / edit / cancel, "As the coordinator relays": picked, `lanex msg read --answer`; act on it only if it
  names your question, say which (its id, the owner's words) and `lanex msg ack` it; none: ask again in plain
  text. Another session picks the lane up in the same worktree, on any free host.
```

`rules/coordinator.md`, "Starting a lane" (the standard first message's standing rules):

```markdown
- **Starting a lane:** `lanex open <lane> --repo <path>`, `create_session` at the lane's place, on the task's
  model, titled with the task. The standard first message, for a stranger: the lane, the repo and its worktree (work only
  there), `lanex state <lane> running` first; to read (the repo's instruction file, the log's newest three entries, the task, its plan's status notes); the task, `Model:`, `Needs:`; the owner's yes, quoted; the standing rules (questions as approve / edit / cancel; for the owner: one notification, `lanex state <lane> waiting`, the question in plain text, last, the turn ended, never a question box: it holds the turn, no relay reaches it; one shown anyway carries "As the coordinator relays", `lanes.md`); the end (`./test` or the repo's checks, `lanex merge`, a log entry,
  `lanex close <lane>` from the main checkout when finished, `lanex state <lane> stopped "<next>"`
  only if it carries on; the hand-over block).
```

`rules/coordinator.md`, "Reports" (the relay names the question it answers):

```markdown
- **Reports** are the board and the log. `bin/lanex-watch --carry <file>` runs in the background, restarted first after each wake (behind a call that asks the owner it starts at his answer), and
  wakes the coordinator with a line its head explains; pass on that lane's newest log entry in a line. `QUIET`: look with `get_session`, one `lanex msg send` or tell the owner; it and `PENDING` repeat until the board changes. **A waiting lane is addressed at once:** if its question is the owner's (the six reasons: irreversible, his hands or eyes, a choice its plan leaves open, outside its plan, money or credit, starting the next session), put it to him in your session as approve / edit / cancel and
  relay the answer: `lanex msg send <lane> --kind answer --owner-words "<his words>" "<the question, the answer>"` (only if said to you); otherwise answer the lane (`lanex msg send`, with the reason) and tell him.
```

## The word counts

| What | Before | After |
|---|---|---|
| `rules/coordinator.md` (limit 860) | 860 | 860 |
| `rules/lanes.md` | 308 | 388 |
| the six imported files | 1653 | 1733 |
| the six files' limit (`tests/rules_test.sh`, `AGENTS.md` twice) | 1653 | 1733 |

- **`lanes.md` gained exactly 80**, the most the task allows; the first draft was 85 and was shortened ("all the
  same" to "anyway", "until it is answered" to "until answered", "act on that answer" to "act on it").
- **`coordinator.md`: 21 words in, 21 out, no rule gone.** In: "in plain text", "no relay reaches it; one shown
  anyway carries "As the coordinator relays", `lanes.md`" (first message), `"<the question, the answer>"` (the
  relay). Out, wording only, from the two bullets changed: "as the first act" to "first"; "what to read" to "to
  read"; "then" three times; "from the repo's main checkout when its work is finished" to "from the main checkout
  when finished"; "only when the lane carries on" to "only if it carries on"; "(the six reasons a session waits
  for him: ...)" to "(the six reasons: ...)", the six still listed; "in the coordinator's own session" to "in
  your session". "it holds the turn" stays.

## The rest of the task

- **Step 1, seen failing:** `tests/rules_test.sh` exit 1 with the six lines the step names (`As the coordinator
  relays` and `plain text` of `coordinator.md`; the four of `lanes.md`). `check "$coord"` also holds `never a
  question box` now.
- **Step 4:** the test's comment says why the limit rose, as for the earlier raises.
- **Step 6, `AGENTS.md`'s `bin/lanex-msg` bullet:** the lane's question rule and `read --answer`; the hook
  `PostToolUse-ask` at a question box's end (the template's two lines); the mark per session (`message_seen`,
  schema 2, 24 hours, never once acknowledged); this plan's name beside the other.
- **The plan's boxes are not ticked:** the plan is not in this task's `Writes:` line (as Tasks 1 and 2 found).

## The checks

- `tests/rules_test.sh`: `OK: the rule files hold (1733 words)`, exit 0. `shellcheck tests/rules_test.sh`: clean.
- `grep -c "As the coordinator relays" rules/lanes.md rules/coordinator.md`: `rules/lanes.md:1`,
  `rules/coordinator.md:1`.
- `./test` was not run: a job runs only its `Run:` lines (Task 4's session runs it before the merge).

## Next

Task 4 (a session): the owner's look at these bullets and the limit's raise shown with the diff, the box to
schema 2, the merge. The lane holds nothing; nothing is only on a host; the branch `msgbus` is not merged.
