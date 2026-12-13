# 2026-12-13 · lane kord-name · the coordinator's name is a setting

Model: sonnet. The owner's yes: "yes/approved"; his reason: "I'm picking `kord` but someone else or another deployment might want to use `orc`".

## Done

- `lanex coordinator name [<new>]`: prints the name (default `kord`) or sets it (letters, digits, `-`, at most 32; else exit 2). Kept in `$LANEX_HOME/coordinator-name`; the bare `lanex coordinator` show ends with `name=<name>`
- `rules/coordinator.md`: the name comes from `lanex coordinator name`, the title is `<name> YYYY.MM.DD`; two small trims keep it at 860 words
- Documented in `bin/lanex`'s usage and `docs/lanex/commands.md`; tests in `tests/lanex_coordinator_test.sh` (default, set, show, refused names)
- The name is not set on this host (default `kord`). The Go lanex is not changed: the setting is in the bash one only

Next: nothing planned.
