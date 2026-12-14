# 2026-12-14 · lane chain-pins · a chain pins whole folders only when it reaches a host

Model: opus, started by the coordinator on the owner's yes ("Approve as is", about 23:05 UTC) to "one so a chain
locks only its tasks' listed files". Code, tests and docs only: no host changed. The lab's side is lane
`chain-pins-lab` of the lab repo.

## Why

A running chain pinned `pinned_always`, the lab's whole `ansible/roles`, `group_vars`, `host_vars`, `tasks`. So any
lane whose merge touched any role or variable file waited for the chain to end, even with no real overlap. That
evening a lane adding one host to the variables waited on a build chain that only wrote and tested code.

## Done

- **`bin/jobx`:** a new setting, `pinned_live`: paths only a **live** chain pins. A chain is live when a task
  claims something (`Needs:` other than nothing or the owner), names `Touches: host|guest|state`, or runs
  `ansible-playbook` or the tofu wrapper (`live_reasons`). Every other chain is a **build** chain: it pins what its
  commands name and `pinned_always`. The manifest says which (`"pins"`), and `jobx preview` prints it with the
  reasons. With no `pinned_live` set, nothing changes for a host.
- **Found and fixed on the way:** a path under another pinned path (`ansible/roles/r` beside `ansible/roles`) made
  `git ls-tree` list the folder's entries instead of the folder. A role added later would not have been pinned.
  Nested paths are now dropped.
- **Not taken: pinning each task's `**Files:**` lines.** Those are what a task writes. Step 0 diffs the worktree,
  which holds the chain's own commits, so pinning them would stop the chain at its own first commit. They are also
  free prose (brace lists, "role `x`") that cannot be read reliably. A clash on a written file is a merge
  conflict, not a different effect on a host.
- **The safety case:** `docs/jobx/pins.md`. In short: a playbook reads far more than it names (roles, every
  group's variables), so a live chain keeps the whole folders. A build chain's commands act only on the worktree.
  The narrow pin trusts the plan's declarations: a script that reaches a host with no `Touches:` or claim is read
  as a build step.
- **A review (a fresh agent) found** that a `Run:` line as a permission pattern (`ansible-playbook:*`) or the
  playbook as a module (`python3 -m ansible.cli.playbook`) read as a build step: a playbook is now found by any
  word naming it. Not fixed here, written in `docs/jobx/pins.md` "Its limits": neither form is refused by
  `command_refusals` (so such a line runs a playbook with no `--limit`), and a claude job in the judged mode may
  run more than its `Run:` lines. Both are worth their own change.
- **Tests:** 7 new in `tests/jobx_test.py` (`test_pins_*`), each seen failing first. The seed gained four files
  (another role, a variables file, `requirements.yml`, a tool).
- **Docs:** `bin/jobx`'s head, `AGENTS.md`, `docs/jobx/pins.md`.

## Next

The deploy waits for the lab's side, and that waits for the running chain (jobs 291-292) to end. Then: merge the
lab lane, which holds this commit's hash in its role's "needs commit" check, and run the role on the job runner.

Next block: the lab's side of chain-pins (its own lane in the lab repo): merge and deploy once the running chain has ended, model sonnet.
