## 2026-12-07: the coordinator reports through the board

Lane `coordinator-quiet`, model sonnet. Owner's yes (coordinator, 18:35): lanes report through the board and their
log entry, sessions are archived in one sweep, running lanes get messages only for safety or a decision.

- **Why:** `send_message` and `archive_session` show the owner an approval prompt on every call; no allow rule
  silences it.
- **`rules/coordinator.md`:** the standard first message ends with the lane's state and log entry as its report
  (no `send_message` back); "Reports" are a background poll of `lanex` plus the newest log entry; a lane's
  `send_message` only for what the board can't carry; new bullet for messages to running lanes; "Tidying" is one
  sweep when places run short or at hand-over, conditions kept. The hand-over lists lanes still running, not
  sessions owed a report. Shortened elsewhere: 719 words, limit 720 unchanged.
- `./test` green.

Next block: the coordinator in a fresh session, first step: what's the state? Model sonnet.
