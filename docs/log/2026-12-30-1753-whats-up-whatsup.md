# 2026-12-30 · lane whats-up · `/whatsup`: a session says how it stands

Model: opus. Started by the coordinator on the owner's yes to its proposal (2026-12-30): "yes, perfect addition to the situations too".

## Done

- `skills/whatsup/`: `SKILL.md` (waiting on the owner, waiting on something else, in progress, stopped, done and saved;
  a session with no lane; the coordinator's overview; the self-archive on the owner's yes) and `look`, the read-only facts it
  starts from. `look --saved` is the check before "done and saved" and again before the archive
- `rules/handover.md`, `rules/coordinator.md`: its answer is no closing message; both files within their limits
- A host links the folder into `~/.claude/skills/` (README). Open sessions pick it up without a restart
- The trials, before and after: `tests/behaviour.md` "What's up?"

## Found

- **A mistake of this session:** ac464db was merged with `tests/rules_test.sh` failing (`handover.md` one word over, a phrase
  split over two lines): the suite's output was not read before the commit in the same command. Fixed in 0a6bd7d, the next merge
- `tests/lanex_watch_test.sh` ("full: 'DEADLINE'") fails when the machine is overloaded (load over 20); it passed three times after

Checked: `./test` whole on 0a6bd7d, exit 0; after it only the skill's text and `behaviour.md` changed, with `tests/whatsup_test.sh`,
`tests/rules_test.sh` and `tests/no_lab_values_test.sh` again. Tried: the five situations, no lane, an answered question and the
coordinator's view in headless sessions on a throwaway board; in progress, and done and saved with the self-archive, in real
sessions. Not run: the archive's last step to its end (the app's approval is the owner's); `/whatsup` typed in the phone's app.

Next block: nothing planned here.
