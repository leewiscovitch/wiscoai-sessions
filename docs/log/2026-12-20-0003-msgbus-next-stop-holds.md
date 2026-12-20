# 2026-12-20 · lane msgbus-next · stop-yes T3: a `stop` holds a lane at its next tool call

Model: opus. The same session as T1 and T2; the owner's yes relayed by the coordinator (message 529, "Approve as
is"). A fable reviewer read the diff before the merge, as the task says.

## Done

- `hooks/msg-pre`, the launcher: with no `inbox/.stop.*` and no `inbox/.approved.*` it starts nothing; else it runs
  `lanex-msg hook PreToolUse` and exits 0 whatever that did. Measured with nothing held: 9.4 ms mean a call
  (`#!/bin/bash`; `#!/usr/bin/env bash` was 15.2, over the plan's 15)
- The template's line `[ -e "<home>/pre.off" ] || msg-pre; exit 0`: the kill file before any file of the repo is
  read; never exit 2, so a broken launcher holds nothing
- `lanex-msg hook PreToolUse`: for a lane `msg.conf`'s `stop=` names, every tool call (a subagent's too) is refused
  from the stop file alone while it holds a stop, but one plain `lanex msg ack|read|list|status|send`; the refusal
  names each stop and its ack; then the stops are marked shown. The fuse lets a session go after 20 refusals
- The reviewer's three Important findings fixed with tests: a held call with an input over a megabyte passed; a
  line break between `lanex` and `msg` passed (two commands); a fuse that could not write held for ever
- Tests: `TestPre` (18) and `tests/msg_pre_test.sh` (the launcher, the template's line through `sh -c`);
  the contract (`docs/lanex/msg.md` "`PreToolUse`: a `stop` holds"), `docs/lanex/hooks.md`, `AGENTS.md`

## Next

Merged, no host changes: no settings hold the line, no `msg.conf` holds `stop=`. L1 (the refusal tried on live
sessions, by hand, in the adopting project's lane) is next for Part B, model per its head; L3 beside it.

Next block: stop-yes L1 (the refusal on live sessions) in the adopting project's lane, model opus.
