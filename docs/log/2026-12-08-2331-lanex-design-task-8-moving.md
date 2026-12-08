## 2026-12-08: `lanex` as a tool, Task 8: moving over, in code

Lane `lanex-design`, model opus, unattended; started by the coordinator on the owner's yes ("code only, no
hosts"). `bin/lanex` is still the script; the Go binary is `build/lanex`, on no path; no board, host or lane was
switched.

- **Built:** `lanex migrate [--from]` (the script's `things`, `claims/`, `lanes/` into the board in one commit
  `migrate -`; `open` as `queued`, `repo=` as a name with `repos` written; refused on a board that is not empty or
  a lane whose `worktree=` is not `<repo>-<lane>`); `lanex primary <name>` (the switch pushed to the new primary,
  then to every remote, the old one too); a host follows a moved primary by itself, in writes and reads, but not a
  remote that missed a switch back; `lanex doctor` (each remote's line, the behind ones pushed, different files
  merged in a `doctor -` merge commit, the same file on both sides named and nothing changed; missing repos paths
  and pending writes said)
- **Tests:** `tests/go/migrate_test.sh` (the script's home made by the script, twice refused, a bad worktree;
  the switch with the old primary out, the following, the switch back not followed; doctor same, behind, apart,
  conflict, the host's checks, a remote out of reach). Written first, seen failing
- **Not done here, moved to Task 9:** the sentence in `rules/lanes.md` (the board in git, the hooks report the
  state): every session reads that file now, and it is not true until the switch. The text, counted to the
  1625-word limit, is in Task 9 Step 3
- **Found:** `main` fails `tests/rules_test.sh` since 9737a22 (`rules/coordinator.md` 740 words, limit 720; not
  this lane's file); the coordinator was told
- `./test` passes but for that one file

Next block: Task 9 of the plan (the switch) in lane `lanex-design`, model opus: the owner's moment, every lane stopped or closed.
