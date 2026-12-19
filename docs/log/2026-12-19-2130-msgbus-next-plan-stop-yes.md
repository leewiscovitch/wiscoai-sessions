# 2026-12-19 21:30 UTC · lane msgbus-next · the plan of the box's steps 5 and 6, old notes folded in

Model: fable. Started by the coordinator; the owner's yes to it, 2026-12-19 about 21:25 UTC, to "Plan msgbus steps
5 (stop) and 6 (your yes through the box) now, with msg-old's fix folded in [...]": "Approve as is". Only the plan;
nothing is built, no host changed.

## Done

- **The plan:** `docs/superpowers/plans/2026-12-19-msgbus-stop-yes.md`. Part A old notes (T1), Part B `stop` (T2,
  T3, the trial L1, the rollout L2, the coordinator's rule T5), Part C the owner's yes (the trial L3 as a gate, T6
  to T9, L4, L5). T tasks are this repo's, L tasks the adopting project's, in neutral words
- **Why old notes come back, read from the adopting project's box:** the flow plan's 24 hours ("new to a
  session"), not the second showing of an unacknowledged message. A new coordinator is a new session of its lane;
  in eight hours 67 such showings, all notes. **The fix, the owner's "approved"** (in the lane's session, 21:30
  UTC): a `note` or `nudge` is shown whole to one session of a lane; the next gets a count once and `lanex msg
  read --notes`; `answer`, `question`, `task` and `stop` keep the 24 hours. It closes the flow plan's open task too
- **`stop`, the calls:** one `PreToolUse` line for both steps, whose shell text holds the kill file
  (`<home>/pre.off`) and always exits 0, so a broken script holds no session; a launcher that starts nothing
  while no lane is held or approved; the refusal read from a file the watcher writes (no database), one call
  earlier than the design's table; a fuse at 20 refusals; off for every lane until `msg.conf` names it
- **The owner's yes, the calls:** the trial first and it decides (three verdicts written down); the yes used in
  the database before the allow is printed; roles decide who writes a yes, and the tool refuses to ask on a box
  without them; `jobx gate` reaches it through one setting
- **The order with lane `approvals`:** its live proof first, then T8 and L4; all else beside it
- Read on the way: the session program's documentation of `PreToolUse` (the plan's section; an allow's reason is
  not shown to the model; deny and ask rules count whatever a hook says; `deny` beats `allow`)

## Next

T1 then T2 in this lane (both change `bin/lanex-msg`), model opus; L3, the trial on a throwaway guest, in the
adopting project's lane, model fable, beside them.

Next block: stop-yes T1 (old notes) in lane msgbus-next, model opus.
