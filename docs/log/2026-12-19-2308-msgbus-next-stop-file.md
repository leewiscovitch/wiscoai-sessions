# 2026-12-19 · lane msgbus-next · stop-yes T2: a `stop` can be sent, and stands in the lane's stop file

Model: opus. The same session as T1 (the coordinator's start, the owner's "Approve as is" to T1 then T2).

## Done

- `lanex msg send --urgency stop` is no longer refused. Such a message stands in `<home>/inbox/.stop.<lane>` (one
  JSON object a line: id, from_lane, sent, body), written by the watcher from each sweep and, through its one
  `psql`, after each notification; a showing hook or `read` that gives a stop adds it (a host whose watcher is dead
  still holds); `ack` takes the id out, and with the box down releases this host only (exit 3, one line saying so;
  the next sweep brings it back until the row is acknowledged)
- `lanex msg status` gains `pre: on | off (pre.off)` and `stops: <lane> <id>, ... | none`
- Eight tests (send, the sweep, a notification, an expired stop, a showing, ack, ack with the box down, status);
  the contract (`docs/lanex/msg.md`: send, ack, status, the watcher's table and sweep)
- Nothing is refused yet: until T3's line is in a host's settings a stop is a `next` message that wants an
  acknowledgement

## Next

stop-yes T3 (the refusal, its launcher `hooks/msg-pre`, the kill file, the fuse) in a session, model opus; L3 (the
trial of Part C) in the adopting project's lane beside it.

Next block: stop-yes T3 in lane msgbus-next, model opus.
