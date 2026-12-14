# 2026-12-14 · lane approvals-s · approvals Task 5: the manifest, `Touches:`, `Writes:`, `jobx preview`, step 0, the stops

Model: opus, on the lab's controller; the plan and its status are in the owner's lab repo (approvals plan Task 5).
The owner's yes relayed by the coordinator: "anything waiting can go/approved" (2026-12-13, about 22:12 US Eastern).

## Done

- `jobx`: a task's `Touches: <kind> <name> [<id>] [on <node>]` (guest, host, file, state; a guest needs its id),
  `Writes: <glob>, ...` (default `docs/log/*`) and `Plan:` lines with a shape's resource lines are read
- `submit --chain` writes the chain's **manifest** (`chains_dir`, root's by `sudo install`): name, plan, lane, repo,
  lanex-chain's fingerprint, the commit of `origin/main`, the pinned paths with their object ids, each job's step.
  The **approval id** is its SHA-256 without the commit, so a ticked box or a log entry does not move it while a
  pinned file does (the design says both; the commit stays in the manifest for step 0's diff). Each job's rules
  carry the id and its step; the release comment and the approvals log name the id (they named the fingerprint)
- Refused at submit, every one named: the settings' `forbidden` (`{pattern, why}`), an `ansible-playbook` with no
  `--limit` or a `--limit` part no `Touches: host` names (negations pass), the tofu wrapper (`tofu_wrapper`) with a
  verb not in `tofu_verbs` or a folder of `tofu_held`
- `jobx preview <plan> [<chain>]`: lanex-chain's block, the id, the pinned paths, each step, what would be held, every
  refusal (exit 1 with one); nothing submitted, no manifest written
- `run` step 0 (after the place, before the claims and the gate): the manifest has the id the job was submitted
  under, the job's step worked out again from the worktree's plan is the manifest's, the pinned paths are the
  commit's, each `Touches: guest` passes `guest_check`. Else exit 7, the lane waiting, the hooks' `stop`; nothing
  claimed or begun. An answered job passes it again (the lab's Task 4 finding 1)
- The way out, for a job with an id: a claude run's denials are a stop (commands quoted); its commits outside
  `Writes:` (the plan itself allowed, for its boxes) are a stop and are not pushed; a script's exit not 0 is a stop,
  not the gate's end; a playbook's recap must name only `Touches: host` hosts with `unreachable=0 failed=0`
- `approve` refuses a manifest replaced since the submit, or a pinned file main changed since; the gate's id uses
  the approval id
- `lanex-chain approve` after an `answer` kept nothing of it (the record is rebuilt): the answered task met its
  `Ask:` again (found on a host's chain on 2026-12-14). The answer (and `skipstart`) now stays when the segment's
  print is unchanged; a test that failed before the fix
- Tests: 30 new in `tests/jobx_test.py` (each refusal, each step-0 failure, each stop, the id stable across key
  order and a tick and moved by a pinned file, preview); old ones changed only where the id replaced the
  fingerprint in comments and the log, and the fake run's default lost its denial

## The review (fable), and what it changed

Six Important findings, each fixed with a test: a single-task submit of an approved chain skipped the manifest (it
now carries the chain's id and steps, refused when the task changed); an approved chain submitted again got a new
id nobody approved (now held unless the manifest is the one approved; a chain approved with no manifest is held
too); `--limit` widened by a second `--limit`, an empty part, negations only, `-lX` inside `--tags`; a playbook or
tofu not written as the command (`bash -c`, `$(...)`, `env`, `./tofu/run`, `tofu -chdir`); paths not pinned (`-e
@file`, `VAR=path`, a trailing slash, a script not on main, now refused). Minors fixed: commits outside `Writes:` are
read against what is pushed (a stop's leftovers and script jobs' commits too), a failed diff is a stop, a stop with
such commits never pushes, step 0 fails closed on a step not in the manifest, backticks in `Touches:`, plain submits
ignore `Touches:`, cancel's log id. Left: `-e ansible_host=<other>` re-aims an approved host (shown in the manifest,
approved literally).

## Not done here

- `tofu/run apply-shape|apply-file` opened to the lab's main tofu folder over SSH (a lab-side item of the task):
  left for its own task (the lab's log says why)

## Next

The lab's side and the proof: the lab's log entry of the same task.
