# 2026-12-30 · lane collections-pin-rules · jobx takes a job's collections from the store only; an old entry's two lines

Model: opus. The owner's yes, given in the coordinator's session and relayed by it (2026-12-30): "yes to all", to a list with "stop `jobx`
asking Galaxy at all" and "an old log entry in that public repo names your private lab repo. Proposal: edit those two
lines. The name stays in git history."

## Done

- `bin/jobx`: with `collections_store` set, the store is the only source. No exact match: the job is refused, the line says what is
  missing, nothing begins, `ansible-galaxy` is not run. Without the setting nothing changes
- The tests first: 12 failures before (Galaxy was asked), none after; one new test (a refusal keeps the worktree's old collections
  and is not taken for an install)
- `docs/jobx/collections.md`: the same, and why a list by git commit is the one to prefer
- `docs/log/2026-12-24-0601-check-guard-check-guard.md`: two lines no longer name the adopting project. The one exception to
  "never edit an old entry", on the owner's word; no history rewritten

Checked: every part of `./test`, in two runs (the first cut off by its own time limit after 13 scripts, all passed; the other four, the Go build,
vet and tests, and `tests/go/` run after it). Not run: `./test` whole in one go; a real job (the adopting project does that).

## Next

The adopting project places the new `jobx` on its job runner, its store filled first.

Next block: nothing planned here.
