# What a chain pins, and why that is enough

The pinned paths in a chain's manifest (`bin/jobx`'s head: "The manifest"). Every pinned path's object id is
part of the approval id. Step 0 of each job stops (exit 7, "the chain changed since it was approved") when a
pinned path differs from the manifest's commit. `jobx approve` refuses when main has changed one. Made on
2026-12-14 (lane chain-pins), after an evening when every lane that touched any role or variable file waited for
a running chain: the chain pinned whole folders, and that chain only built and tested code.

## The rule

- **Every chain** pins what its commands name: each path of the tree an `Allowed:` or `Run:` line names (after
  its `cd`; a word, `VAR=<path>`, an option's `=<path>` or `@<path>`), the tofu wrapper's folder, and the
  settings' `pinned_always`. It does not pin the plan, whose text is `lanex-chain`'s fingerprint, or what a task
  writes (`Touches: file`).
- **A live chain** also pins the settings' `pinned_live`: the folders a playbook reads (a project's roles,
  variables, included task files, the collections' list). A chain is live when one of its tasks:
  - claims something (`Needs:` other than `nothing` or the owner),
  - names `Touches: host`, `guest` or `state`, or
  - has a command that is `ansible-playbook` or the tofu wrapper.
- **A build chain** is every other chain: it only reads and writes its own worktree (tests, lint, edits,
  commits). It pins only what its commands name and `pinned_always`.
- The manifest says which (`"pins": "live"` or `"build"`). `jobx preview` prints it beside the pinned list, with
  the reasons for a live one: `pinned (a live chain: Task 2 runs a playbook): ...` or
  `pinned (a build chain: no step reaches a host): ...`.
- With no `pinned_live` in the settings, every chain pins `pinned_always`, as before. A project narrows the pin
  by moving its folders from `pinned_always` to `pinned_live`.

## Why the narrow pin is safe

The pin exists for one promise: what the owner approved is what runs. A command's effect depends on the files it
reads, so a file it reads must not change between the approval and the run without a new approval.

- **A live command's effect depends on more than it names.** A playbook with `--limit host-a` runs every role
  its plays give that host. Those roles include other roles and task files. Their variables come from
  `group_vars/all`, every group of the host, `host_vars/host-a`, and role defaults. A role can delegate to other
  hosts. Another lane that adds a host to a list in `group_vars/all` can change what that playbook does on
  `host-a`. Working out exactly which files a play reads is the playbook engine's job. A guess that is too narrow
  is a hole nobody sees. So a live chain keeps the whole folders: such chains are short host moments, usually
  with the owner there, and their pins hold other lanes only while they run.
- **A build command's effect stays in the worktree.** A test, a linter or an edit gives a different result when
  a file it reads changes. The worst that does is a failed check or a commit that `lanex merge` and its checks
  see again. It changes no host. What the owner approved there is "these commands, on this code"; the code its
  commands name is pinned.
- **A role or variable another lane changes** reaches a build chain only if one of its commands names it. Then
  it is pinned (`ansible-lint roles/x` after `cd ansible` pins `ansible/roles/x`). Otherwise it is read at most
  by a test runner, and was never pinned before either: the old whole-folder pin left `tools/` and the tests
  unpinned too.
- **A file the chain writes** is not pinned. Step 0 diffs the worktree, which holds the chain's own commits: a
  pin there would stop the chain at its own first commit. A clash with another lane's change to the same file is
  a merge conflict at `lanex merge`, not a different effect on a host.

## Its limits

- **The narrow pin trusts the plan's declarations.** A task that reaches a host through a script, with no
  `Touches:` line and no claim, is read as a build step. Such a script reads its targets from the project's
  variables, and those are no longer pinned for it. A plan that reaches a host says so (`Needs:` or `Touches:`);
  the chains rule already asks for that, and the approval shows it. A reviewer of a chain looks for a script that
  reaches a host without a `Touches:` line.
- **A claude job in the judged mode** (`auto`, a model not in `fixed_models`) may run more than its `Run:` lines,
  as far as the classifier lets it. With no `Run:` line that names a playbook, no claim and no `Touches:` line,
  such a step counts as build. If the model then ran a playbook or reached a host on its own, it would act outside
  its task: the gate out stops a denial, but the pin does not cover that run. That was so before as well, since
  the whole-folder pin never fenced the model's own choices.
- **A playbook is found loosely:** any word of a command that names `ansible-playbook` or `ansible.cli.playbook`
  makes the step live, so a `Run:` line written as a permission pattern (`ansible-playbook:*`) or the playbook
  run as a module counts. Whether such a line should be refused outright is `command_refusals`' question, not the
  pin's: today neither form is refused (a review on 2026-12-14 found it; left for its own change).
- **`pinned_always` is for what every command reads**, whatever it is: in an Ansible project, the collections'
  list (`requirements.yml`), whose versions change every module a lint or a render test uses.
- **A path under another pinned path** is dropped from the list: the folder already covers it. Kept, `git
  ls-tree` would list the folder's entries instead of the folder, and a file added to it later (a new role)
  would not be pinned. Found and fixed on the same day.

## A chain's own writes

Added the same evening, after the chain that started all this stopped at its own work. Its Task 4 adds a row to
the project's check script and also runs that script; its `Writes:` names it. `lanex-chain end 4` saw the
script's hash change and said "the chain changed since it was approved". It would do that every time, and so
would job 292's step 0, because the script was in the manifest's pins. The fingerprint is there so that a
session cannot pass a gate by editing the check that judges it. A blanket "the task's own changes don't count"
would remove exactly that guard. So the exemption is narrow:

- **lanex-chain.** `begin`, once its gate has held, keeps the hash of every fingerprinted file (`<lane>.begin`
  beside the record). At `end`, or at the owner's `approve --through` while the segment runs, a fingerprint that
  differs passes only when all three hold:
  - Each file that differs from that snapshot is named by the segment's own `Writes:` line. That line is part of
    the approved, fingerprinted text, so a session cannot widen it.
  - The file was there at `begin`. A file the segment made is taken as absent; a deleted file is never own.
  - With those files at their `begin` hashes, the chain's fingerprint is the approved one. The plan's text and
    every other file are unchanged.

  On a pass, the history gets an `own` line naming the files, and their new contents become the approved ones for
  the rest of the chain. A change from outside after the pass still stops the next `begin`.
- **jobx step 0.** A pinned path that differs in the worktree is the chain's own when a step up to this one (an
  earlier task, or this task's earlier attempt) names it in `Writes:` and main has not changed it since the
  approved commit. Then the change is the lane's commits, not another lane's come in by a rebase. The run's output
  says `step 0: written by the chain itself: <paths>`.

Why that is safe enough:

- **The owner approved the write.** The task's text, with its `Writes:` line, was approved, and the plan says what
  the change is for.
- **The change can only be the segment's.** `begin`'s gate held, so every file was the approved one when the
  segment began, and one writer works in a lane's worktree. On the jobx side, main not having touched the path
  rules out another lane.
- **What is left.** A session could weaken the check it was approved to edit (a test script made to pass
  everything). That is the same trust as any code the task writes. It shows: the history's `own` line and step 0's
  note name the files. The commits outside `Writes:` stay a stop (jobx's gate out). No later check catches a
  weakened check by itself: the lane's merge and the nightly full check both run the changed script. What catches
  it is a person or a reviewer reading the diff, which the `own` line points at. A plan whose checks matter more than
  that keeps its check scripts out of `Writes:`, and then any change to them stops the chain as before.

## For the coordinator

A lane may merge while a chain runs when its changes touch none of the chain's pinned paths. The list is in the
manifest (`<chains_dir>/<lane>.<chain>.json`, key `pinned`) and in `jobx preview <plan> <chain> --lane <lane>`.
Only a live chain holds whole folders. A build chain holds only the files its commands name.
