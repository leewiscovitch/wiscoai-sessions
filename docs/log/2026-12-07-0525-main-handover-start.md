## 2026-12-07: the hand-over start goes live (plan Tasks 2 to 4)

From the owner's main host, model opus, roadmap row 9 of the lab, started by the coordinator.

- **The lanes points:** all six of the design's "Lined up with lanes", and the rest, approved by the owner as is
- **Task 2:** an allow rule for the archive call in the host's managed settings does **not** silence its prompt:
  the connector asks, with no "always allow". Taken out again. `create_session` asks too: a hand-over is three
  answers
- **Task 3:** `rules/handover-start.md` (560 words, not imported) and its bullet in `rules/handover.md` (the six
  files 1611 of 1625), guarded by `tests/rules_test.sh`; `tests/behaviour.md` new
- **Task 4, partly:** the core passes (run 1c: dialog, start, check, self-archive). Archiving a session does not
  end the sessions it started (into the lab's lanes spec). Fixed on the way: the bullet now always sends a closing
  session to the file; the end's order; the full 90 s. Open: a value typed over, the waiting start, free text,
  the report to the right session (sonnet still names itself), runs 5 and 8
- Left on `host-b` for the owner to archive: the successors `Answer "ok" and stop` (runs 1c, 1d, 3) and `Answer
  with the number 12` (run 2b)

Next: the plan's Task 4 rest (runs 2, 3, 7, 5, 8 and the report fix), one run at a time, on the main host, model opus.
