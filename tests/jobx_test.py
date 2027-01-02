#!/usr/bin/env python3
"""Offline tests of bin/jobx (moved here from the owner's lab repo, where its plan's Tasks 7 and 8 made it). No Slurm, no model, no network: stand-ins for
sbatch, squeue, scontrol, scancel, sacct, claude, lanex, lanex-chain and sudo sit at the front of PATH. Each records its
arguments (one JSON list a line in <tmp>/rec/<command>, and "<command> <args>" in <tmp>/rec/ALL, in call order)
and answers by the rules in $FAKE_RULES ({"<command>": [{"match": "<substring of its arguments>", "out": "...",
"rc": 0, "sleep": 0}]}, the first rule that matches wins; none: empty output, exit 0). sbatch prints the next job id
(1001, 1002, ...) and keeps a copy of the batch script it was given; sudo drops its own options and runs the rest.
git is the real one, on repositories made in the temporary folder (an origin and its clone).
    python3 tests/jobx_test.py        (from the repo root; tests/jobx_test.sh runs it for ./test)"""
import datetime
import grp
import hashlib
import shlex
import json
import os
import pathlib
import re
import pwd
import subprocess
import sys
import tempfile
import time
import unittest

HERE = pathlib.Path(__file__).resolve().parent
TOOL = HERE.parent / "bin" / "jobx"
FAKES = ("sbatch", "squeue", "scontrol", "scancel", "sacct", "claude", "lanex", "lanex-chain", "sudo",
         "ansible-galaxy", "credit-reserve", "credit-settle", "credit-exhausted", "ssh", "ansible-playbook",
         "wall", "key-helper")

STUB = r'''#!{python}
import json, os, pathlib, sys, time
name = pathlib.Path(sys.argv[0]).name
rec = pathlib.Path(os.environ["STUB_REC"])
args = sys.argv[1:]
with open(rec / name, "a") as f:
    f.write(json.dumps(args) + "\n")
with open(rec / "ALL", "a") as f:
    f.write(name + " " + " ".join(args).replace("\n", " ") + "\n")
if name == "sudo":
    for r in json.loads(pathlib.Path(os.environ["FAKE_RULES"]).read_text()).get("sudo", []):
        if r.get("match", "") in " ".join(args):
            sys.stderr.write(r.get("err", ""))
            sys.exit(r.get("rc", 0))
    rest = list(args)
    while rest and rest[0].startswith("-"):
        opt = rest.pop(0)
        if opt in ("-u", "-g"):
            rest.pop(0)
    os.execvp(rest[0], rest)
if name == "sbatch":
    counter = rec / "sbatch.next"
    n = int(counter.read_text()) if counter.exists() else 1001
    counter.write_text(str(n + 1))
    script = [a for a in args if not a.startswith("-")]
    if script:
        (rec / ("sbatch.%d.sh" % n)).write_text(pathlib.Path(script[-1]).read_text())
    (rec / ("sbatch.%d.args" % n)).write_text(json.dumps(args))
    print(n)
    sys.exit(0)
if name == "wall":                             # an ask's wall: what it was given, then the command after --
    fds = {k: os.read(int(v), 65536).decode() for k, v in os.environ.items()
           if k.endswith("_FILE_DESCRIPTOR") and not os.environ.get("WALL_LEAVES")}
    with open(rec / "wall.env", "a") as f:
        f.write(json.dumps({"env": dict(os.environ), "fds": fds, "cwd": os.getcwd()}) + "\n")
    rest = args[args.index("--") + 1:]
    os.execvp(rest[0], rest)
if name == "claude":
    with open(rec / "claude.env", "a") as f:
        f.write(json.dumps({"cwd": os.getcwd(), "stdin_tty": os.isatty(0)}) + "\n")
    with open(rec / "claude.genv", "a") as f:
        f.write(json.dumps({k: v for k, v in os.environ.items() if k.startswith("GIT_")}) + "\n")
rules = json.loads(pathlib.Path(os.environ["FAKE_RULES"]).read_text()).get(name, [])
joined = " ".join(args)
for r in rules:
    if r.get("match", "") in joined:
        if r.get("sleep"):
            time.sleep(r["sleep"])
        if r.get("then_rules") is not None:      # what the world looks like after this call (a run's side effect)
            pathlib.Path(os.environ["FAKE_RULES"]).write_text(json.dumps(r["then_rules"]))
        if r.get("sh"):                          # a side effect in the caller's folder (a run's commit)
            import subprocess
            subprocess.run(r["sh"], shell=True, check=True)
        sys.stdout.write(r.get("out", ""))
        sys.stderr.write(r.get("err", ""))
        sys.exit(r.get("rc", 0))
if name == "scontrol" and args[:2] == ["show", "job"] and os.environ.get("FAKE_RUN_KEY"):
    # the job being run, as Slurm shows it: its batch script is the key's (jobx run checks it)
    print("JobId=%s JobState=RUNNING Command=%s/%s.sh" % (args[2], os.environ["FAKE_RULES_DIR"],
                                                         os.environ["FAKE_RUN_KEY"]))
'''

PLAN = """# A plan for the tests

Chain: demo · Tasks 1-3 · Cap: 5

### Task 1: write a file

Model: sonnet · Needs: nothing · Limit: 10m
Run: `touch out/*`
Run: make all
Expect: `test -f out/a` exit 0

- [ ] **Step 1:** `mkdir -p out && touch out/a`

### Task 2: judged work on a host

Model: opus · Needs: host-a (the bench), any pool-b · Limit: 90m
Expect: `true` exit 0

- [ ] **Step 1:** look at host-a

### Task 3: remove the folder

Model: sonnet · Needs: nothing · Limit: 5m
Ask: remove out/ now?
Allowed: `rm -r out`
Expect: `test -e out` exit 1

- [ ] **Step 1:** `rm -r out`

### Task 4: a Run line the deny list forbids

Model: opus · Needs: nothing · Limit: 10m
Run: `scontrol release *`

### Task 5: no model

Limit: 10m

### Task 6: no limit

Model: sonnet · Needs: nothing

Chain: solo · Tasks 7

### Task 7: scripts only

Model: none · Needs: nothing · Limit: 5m
Allowed: `true`
Allowed: `echo two`
Expect: `true` exit 0

### Task 8: none with nothing to run

Model: none · Needs: nothing · Limit: 5m
Expect: `true` exit 0

### Task 9: none with a Run line

Model: none · Needs: nothing · Limit: 5m
Run: `ls`
Allowed: `true`
Expect: `true` exit 0
"""

SHOW = """chain demo of docs/plan.md: 3 segments, fingerprint 0123456789ab
Task 1: write a file  sonnet  needs nothing  limit 10m
  Expect: `test -f out/a` exit 0
Task 2: judged work on a host  opus  needs host-a (the bench), any pool-b  limit 90m
  Expect: `true` exit 0
Task 3: remove the folder  sonnet  needs nothing  limit 5m
  ALLOWED (irreversible): `rm -r out`
  ASK: remove out/ now?
cap 5 (not enforced yet)
notify end
"""

RESULT = {"type": "result", "subtype": "success", "is_error": False, "num_turns": 4, "total_cost_usd": 0.21,
          "session_id": "will-be-replaced", "result": "done", "permission_denials": []}
DENIED = [{"tool_name": "Bash", "tool_use_id": "t1", "tool_input": {"command": "scontrol release 9"}}]

LANE = "demo-lane"

CPLAN = """# A chain with what it touches

Chain: deploy · Tasks 1-3

### Task 1: made

Model: none · Needs: nothing · Limit: 10m
Touches: guest box-1 20191 on node-b
Touches: state scratch
Allowed: `tofu/run scratch apply-shape docs/chain.md 1`
Expect: `true` exit 0

```
Plan: scratch shape
  create res.box["box-1"]
```

### Task 2: configured

Model: none · Needs: nothing · Limit: 10m
Touches: host box-1
Allowed: `cd ansible && ansible-playbook site.yml --limit box-1`
Expect: `true` exit 0

### Task 3: a record

Model: sonnet · Needs: nothing · Limit: 10m
Writes: docs/log/*, docs/records/*
Expect: `true` exit 0

- [ ] **Step 1:** write it
"""

# a build chain: no step reaches a host (no playbook, no tofu wrapper, no Touches: host/guest/state, no claim)
BPLAN = """# A chain that only builds

Chain: deploy · Tasks 1-3

### Task 1: tested

Model: none · Needs: nothing · Limit: 10m
Allowed: `tools/t.sh`
Expect: `true` exit 0

### Task 2: linted

Model: none · Needs: nothing · Limit: 10m
Touches: file docs/records
Allowed: `cd ansible && ansible-lint roles/r`
Expect: `true` exit 0

### Task 3: written

Model: sonnet · Needs: nothing · Limit: 10m
Writes: docs/log/*, tools/t.sh
Run: `tools/t.sh`
Expect: `true` exit 0

- [ ] **Step 1:** write it
"""

CSHOW = """chain deploy of docs/chain.md: 3 segments, fingerprint 5555aaaa5555
Task 1: made  none  needs nothing  limit 10m
Task 2: configured  none  needs nothing  limit 10m
Task 3: a record  sonnet  needs nothing  limit 10m
"""

RECAP_OK = "PLAY RECAP ****\nbox-1                      : ok=3    changed=1    unreachable=0    failed=0    skipped=0\n"


def load_jobx():
    import importlib.machinery
    import importlib.util
    sys.dont_write_bytecode = True                    # no bin/__pycache__ left behind (lanex close refuses it)
    loader = importlib.machinery.SourceFileLoader("jobx_mod", str(TOOL))
    spec = importlib.util.spec_from_loader("jobx_mod", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod



def git(*args, cwd):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


class Jobx(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="jobx-test-"))
        self.fakes = self.tmp / "fakes"
        self.rec = self.tmp / "rec"
        for d in (self.fakes, self.rec):
            d.mkdir()
        for name in FAKES:
            p = self.fakes / name
            p.write_text(STUB.replace("{python}", sys.executable))
            p.chmod(0o755)
        self.rules = {}
        self.write_rules()
        # the repositories: an origin with main, and its clone where jobx expects it
        origin = self.tmp / "origin.git"
        git("init", "-q", "--bare", "-b", "main", str(origin), cwd=self.tmp)
        seed = self.tmp / "seed"
        git("clone", "-q", str(origin), str(seed), cwd=self.tmp)
        git("config", "user.email", "t@example.org", cwd=seed)
        git("config", "user.name", "t", cwd=seed)
        (seed / "docs").mkdir()
        (seed / "docs/plan.md").write_text(PLAN)
        (seed / "tools").mkdir()
        (seed / "tools/hello.sh").write_text("#!/bin/sh\necho hello \"$@\"\n")
        (seed / "tools/hello.sh").chmod(0o755)
        git("add", "-A", cwd=seed)
        git("commit", "-q", "-m", "seed", cwd=seed)
        git("push", "-q", "origin", "HEAD:main", cwd=seed)
        self.repos = self.tmp / "repos"
        self.repos.mkdir()
        self.clone = self.repos / "repo"
        git("clone", "-q", str(origin), str(self.clone), cwd=self.tmp)
        git("config", "user.email", "t@example.org", cwd=self.clone)
        git("config", "user.name", "t", cwd=self.clone)
        self.state = self.tmp / "state"
        self.rulesdir = self.tmp / "rules"          # the role makes it (root's on the machine)
        self.rulesdir.mkdir()
        self.chainsdir = self.tmp / "chains"        # the manifests (root's on the machine)
        self.chainsdir.mkdir()
        self.conf = self.tmp / "jobx.json"
        (self.tmp / "cgroup").write_text("0::/user.slice/user-1000.slice/session-1.scope\n")   # not in a job
        self.conf.write_text(json.dumps({
            "repos_dir": str(self.repos), "default_repo": "repo", "state_dir": str(self.state),
            "rules_dir": str(self.rulesdir), "partition": "jobs", "account": "jobs", "mem_mb": 1500,
            "margin_minutes": 5, "max_turns": 40, "budget_usd": {"sonnet": 2, "opus": 8, "fable": 12},
            "fixed_models": ["sonnet"], "model_licences": {"opus": "opus", "fable": "fable"},
            "session_licence": "session", "owner_licence": "owner",
            "base_allow": ["Bash(git status)", "Bash(lanex-chain stop *)"],
            "deny": ["Bash(scontrol *)", "Bash(sbatch *)", "Bash(sudo *)"],
            "sudo": ["sudo", "-n"], "slurm_user": "slurm", "retry_minutes": 10,
            "seconds_per_minute": 60, "day_cap_usd": 40, "hooks_dir": str(self.tmp / "hooks"),
            "cgroup_file": str(self.tmp / "cgroup"), "approvals_log": str(self.tmp / "approvals.log"),
            "chains_dir": str(self.chainsdir),
            # on the machine root's; here the user's own (the fake sudo runs install as the user)
            "rules_owner": pwd.getpwuid(os.getuid()).pw_name, "rules_group": grp.getgrgid(os.getgid()).gr_name}))

    def tearDown(self):
        subprocess.run(["rm", "-rf", str(self.tmp)])

    # -- helpers ---------------------------------------------------------------------------------------------
    def write_rules(self):
        p = self.tmp / "rules.json"
        p.write_text(json.dumps(self.rules))
        self.rules_path = p

    def rule(self, cmd, match="", out="", rc=0, sleep=0, err=""):
        self.rules.setdefault(cmd, []).append({"match": match, "out": out, "rc": rc, "sleep": sleep, "err": err})
        self.write_rules()

    def set_conf(self, **kw):
        c = json.loads(self.conf.read_text())
        c.update(kw)
        self.conf.write_text(json.dumps(c))

    def jobx(self, *args, job=None, timeout=60, env_extra=None):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "ANTHROPIC_"))}
        env.update(PATH=f"{self.fakes}:{env['PATH']}", JOBX_CONF=str(self.conf), FAKE_RULES=str(self.rules_path),
                   STUB_REC=str(self.rec), LANEX_LANE=LANE)
        if job is not None:
            env["SLURM_JOB_ID"] = str(job)
        if args and args[0] == "run" and len(args) > 1:
            env.update(FAKE_RUN_KEY=args[1], FAKE_RULES_DIR=str(self.rulesdir))
        env.update(env_extra or {})
        return subprocess.run([sys.executable, str(TOOL), *args], env=env, capture_output=True, text=True,
                              timeout=timeout, stdin=subprocess.DEVNULL)

    def calls(self, name):
        p = self.rec / name
        return [json.loads(line) for line in p.read_text().splitlines()] if p.exists() else []

    def all_calls(self):
        p = self.rec / "ALL"
        return p.read_text().splitlines() if p.exists() else []

    def script(self, job):
        return (self.rec / f"sbatch.{job}.sh").read_text()

    def key_of(self, job):
        for line in self.script(job).splitlines():
            if line.startswith("exec ") and " run " in line:
                return line.split(" run ", 1)[1].strip()
        self.fail("no `jobx run <key>` line in the batch script of %s" % job)

    def submitted(self):
        return sorted(int(p.name.split(".")[1]) for p in self.rec.glob("sbatch.*.sh"))

    def holds(self):
        return [c[-1] for c in self.calls("scontrol") if "hold" in c]

    def clear_rec(self):
        for p in self.rec.iterdir():
            if p.name != "sbatch.next" and not p.name.startswith("sbatch."):
                p.unlink()

    # -- submit <plan> <task> --------------------------------------------------------------------------------
    def test_submit_task_batch_script(self):
        r = self.jobx("submit", "docs/plan.md", "1")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.submitted(), [1001])
        s = self.script(1001)
        self.assertIn(f"#SBATCH --job-name={LANE}:1", s)
        self.assertIn("#SBATCH --time=15", s)                 # Limit: 10m and the margin of 5
        self.assertIn("#SBATCH --licenses=session:1\n", s)    # sonnet: the session licence only
        self.assertIn("#SBATCH --no-requeue", s)
        self.assertIn("#SBATCH --mem=1500M", s)
        self.assertIn(f"#SBATCH --output={self.state}/out/%j.out", s)
        self.assertIn("#SBATCH --partition=jobs", s)
        self.assertIn("#SBATCH --account=jobs", s)
        self.assertIn("1001", r.stdout)
        self.assertIn("sbatch", r.stdout)                     # the Slurm line it ran is printed

    def test_submit_opus_licences_and_time(self):
        r = self.jobx("submit", "docs/plan.md", "2")
        self.assertEqual(r.returncode, 0, r.stderr)
        s = self.script(1001)
        self.assertIn("#SBATCH --licenses=session:1,opus:1", s)
        self.assertIn("#SBATCH --time=95", s)

    def test_submit_needs_owner_takes_the_owners_licence(self):
        self.push_plan(PLAN + "\n### Task 7: with the owner\n\nModel: sonnet · Needs: owner · Limit: 5m\n")
        r = self.jobx("submit", "docs/plan.md", "7")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("#SBATCH --licenses=session:1,owner:1", self.script(1001))

    def test_older_names_still_read(self):
        # the older names (Needs: lee, the setting lee_licence) still work, so a host's settings and plans need
        # no change on the day the tool moves
        c = json.loads(self.conf.read_text())
        c["lee_licence"] = c.pop("owner_licence")
        self.conf.write_text(json.dumps(c))
        self.push_plan(PLAN + "\n### Task 7: with the owner\n\nModel: sonnet · Needs: lee · Limit: 5m\n")
        r = self.jobx("submit", "docs/plan.md", "7")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("#SBATCH --licenses=session:1,owner:1", self.script(1001))

    def test_submit_fixed_rules(self):
        r = self.jobx("submit", "docs/plan.md", "1")
        self.assertEqual(r.returncode, 0, r.stderr)
        key = self.key_of(1001)
        settings = json.loads((self.rulesdir / f"{key}.json").read_text())
        spec = json.loads((self.rulesdir / f"{key}.job.json").read_text())
        self.assertEqual(spec["profile"], "fixed")
        self.assertEqual(spec["mode"], "dontAsk")
        allow = settings["permissions"]["allow"]
        self.assertIn("Bash(git status)", allow)          # the base list
        self.assertIn("Bash(touch out/*)", allow)         # a Run: line in backticks
        self.assertIn("Bash(make all)", allow)            # and one without
        # the rules are written as root's, by sudo, not by the user
        self.assertTrue(any("install" in c for c in self.calls("sudo")), self.calls("sudo"))

    def test_submit_judged_rules(self):
        r = self.jobx("submit", "docs/plan.md", "2")
        self.assertEqual(r.returncode, 0, r.stderr)
        key = self.key_of(1001)
        settings = json.loads((self.rulesdir / f"{key}.json").read_text())
        spec = json.loads((self.rulesdir / f"{key}.job.json").read_text())
        self.assertEqual(spec["profile"], "judged")
        self.assertEqual(spec["mode"], "auto")
        self.assertNotIn("Bash(git status)", settings.get("permissions", {}).get("allow", []))
        self.assertEqual(spec["needs"], [{"thing": "host-a"}, {"pool": "pool-b"}])

    # -- Credit: (jobs on the API credit, the submit's side) ------------------------------------------------------
    CREDIT = {"key_helper": "/opt/x/key-helper", "reserve": ["reserve"], "settle": ["settle"],
              "exhausted": ["exhausted"], "models": ["sonnet"]}

    def credit_of(self, job):
        key = self.key_of(job)
        return json.loads((self.rulesdir / f"{key}.job.json").read_text()).get("credit")

    def credit_plan(self, *tasks):
        self.push_plan(PLAN + "".join(tasks))

    def test_credit_head_line_words(self):
        self.credit_plan(
            "\n### Task 7: asks\n\nModel: sonnet · Needs: nothing · Limit: 5m\nCredit: yes\n",
            "\n### Task 8: refuses\n\nModel: opus · Credit: no · Needs: nothing · Limit: 5m\n")
        for task, want in (("7", "yes"), ("8", "no"), ("1", "default")):
            self.clear_rec()
            r = self.jobx("submit", "docs/plan.md", task)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(self.credit_of(self.submitted()[-1]), want, task)

    def test_credit_other_word_refused_at_submit(self):
        self.credit_plan("\n### Task 7: odd\n\nModel: sonnet · Needs: nothing · Limit: 5m\nCredit: maybe\n")
        r = self.jobx("submit", "docs/plan.md", "7")
        self.assertEqual(r.returncode, 2)
        self.assertIn("Credit", r.stderr)
        self.assertEqual(self.submitted(), [])

    def test_credit_other_word_refuses_a_whole_chain(self):
        self.credit_plan("\n### Task 7: odd\n\nModel: sonnet · Needs: nothing · Limit: 5m\nCredit: maybe\n")
        self.rule("lanex-chain", "show", SHOW.replace("Task 3:", "Task 7:"))
        r = self.jobx("submit", "--chain", "docs/plan.md")
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.submitted(), [])

    def test_credit_flags(self):
        self.credit_plan(
            "\n### Task 7: asks\n\nModel: sonnet · Needs: nothing · Limit: 5m\nCredit: yes\n",
            "\n### Task 8: refuses\n\nModel: sonnet · Needs: nothing · Limit: 5m\nCredit: no\n")
        for args, want in ((("1", "--credit"), "yes"), (("1", "--plan"), "no"), (("7", "--plan"), "no"),
                           (("8", "--credit"), "no")):
            self.clear_rec()
            r = self.jobx("submit", "docs/plan.md", *args)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(self.credit_of(self.submitted()[-1]), want, args)

    def test_credit_and_plan_flags_together_refused(self):
        r = self.jobx("submit", "docs/plan.md", "1", "--credit", "--plan")
        self.assertEqual(r.returncode, 2)
        self.assertIn("together", r.stderr)
        self.assertEqual(self.submitted(), [])

    def test_credit_block_writes_two_rules_files(self):
        self.set_conf(credit=self.CREDIT)
        r = self.jobx("submit", "docs/plan.md", "1")
        self.assertEqual(r.returncode, 0, r.stderr)
        key = self.key_of(1001)
        plain = json.loads((self.rulesdir / f"{key}.json").read_text())
        both = json.loads((self.rulesdir / f"{key}.credit.json").read_text())
        self.assertNotIn("apiKeyHelper", plain)
        self.assertEqual(both, {**plain, "apiKeyHelper": "/opt/x/key-helper"})
        for name in (f"{key}.json", f"{key}.credit.json"):     # both root's, as the one is today
            self.assertEqual((self.rulesdir / name).stat().st_mode & 0o777, 0o644)
        installs = [c for c in self.calls("sudo") if "install" in c]
        self.assertTrue(any(c[-1].endswith(f"{key}.credit.json") for c in installs), installs)

    def test_no_credit_block_one_file_as_today(self):
        r = self.jobx("submit", "docs/plan.md", "1", "--credit")
        self.assertEqual(r.returncode, 0, r.stderr)
        key = self.key_of(1001)
        self.assertEqual(sorted(p.name for p in self.rulesdir.iterdir()),
                         sorted([f"{key}.json", f"{key}.job.json", f"{key}.sh"]))

    def test_credit_block_script_job_has_no_second_file(self):
        self.set_conf(credit=self.CREDIT)
        self.jobx("submit", "--script", "tools/hello.sh")
        key = self.key_of(1001)
        self.assertFalse((self.rulesdir / f"{key}.credit.json").exists())

    def test_credit_block_without_a_key_helper_refused(self):
        self.set_conf(credit={"reserve": ["reserve"]})
        r = self.jobx("submit", "docs/plan.md", "1")
        self.assertEqual(r.returncode, 3)
        self.assertIn("key_helper", r.stderr)
        self.assertEqual(self.submitted(), [])

    def test_credit_block_answer_keeps_both_files(self):
        self.set_conf(credit=self.CREDIT)
        self.jobx("submit", "docs/plan.md", "1")
        self.ended(1001)
        r = self.jobx("answer", "1001", "--words", "try again")
        self.assertEqual(r.returncode, 0, r.stderr)
        key2 = self.key_of(self.submitted()[-1])
        both = json.loads((self.rulesdir / f"{key2}.credit.json").read_text())
        self.assertEqual(both["apiKeyHelper"], "/opt/x/key-helper")
        self.assertEqual(self.credit_of(self.submitted()[-1]), "default")

    def test_credit_show_says_what_the_job_wants(self):
        self.jobx("submit", "docs/plan.md", "1", "--credit")
        self.rule("squeue", "", "1001|demo-lane:1|PENDING|Licenses|session:1\n")
        r = self.jobx("show", "1001")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("credit: yes", r.stdout)

    def test_submit_refuses_a_run_line_on_the_deny_list(self):
        r = self.jobx("submit", "docs/plan.md", "4")
        self.assertEqual(r.returncode, 1)
        self.assertIn("scontrol", r.stderr)
        self.assertEqual(self.submitted(), [])

    def test_submit_without_model_or_limit(self):
        for task in ("5", "6"):
            r = self.jobx("submit", "docs/plan.md", task)
            self.assertEqual(r.returncode, 2, (task, r.stderr))
        self.assertEqual(self.submitted(), [])

    def test_submit_unknown_task_or_plan_not_on_main(self):
        self.assertEqual(self.jobx("submit", "docs/plan.md", "9").returncode, 2)
        (self.clone / "docs/local.md").write_text(PLAN)     # in the clone, not on main
        self.assertEqual(self.jobx("submit", "docs/local.md", "1").returncode, 1)
        self.assertEqual(self.submitted(), [])

    def test_submit_task_with_allowed_and_ask(self):
        r = self.jobx("submit", "docs/plan.md", "3")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.submitted(), [1001, 1002])
        self.assertIn("afterok:1001", self.script(1002))
        spec = json.loads((self.rulesdir / f"{self.key_of(1002)}.job.json").read_text())
        self.assertEqual(spec["kind"], "script")
        self.assertEqual(spec["command"], "rm -r out")       # word for word
        # the Ask: task is held, and outside an approved chain the Allowed: job is held too
        self.assertEqual(sorted(self.holds()), ["1001", "1002"])
        self.assertIn(["-n", "-u", "slurm", "scontrol", "hold", "1001"], self.calls("sudo"))

    # -- submit --chain --------------------------------------------------------------------------------------
    def prime(self, *args):
        """The chain submitted once before it was approved (its manifest written), then the record of that
        submission wiped: since approvals Task 5 an approved chain runs unheld only under the manifest it was
        approved with."""
        saved = json.loads(json.dumps(self.rules))
        for r in self.rules.get("lanex-chain", []):
            if r["match"] == "status":
                r["out"] = re.sub(r": (approved|running)\n", ": stopped\n", r["out"], count=1)
        self.write_rules()
        r = self.jobx("submit", "--chain", *args)
        assert r.returncode == 0, r.stderr
        self.rules = saved
        self.write_rules()
        subprocess.run(["rm", "-rf", str(self.rec), str(self.state / "jobs")])
        self.rec.mkdir()

    def chain_ok(self, approved=True):
        self.rule("lanex-chain", "show", SHOW)
        state = "approved" if approved else "stopped"
        self.rule("lanex-chain", "status", f"chain demo (docs/plan.md): {state}\nTask 1: open\nTask 2: open\nTask 3: open\n", 0)

    def test_chain_one_job_per_task_afterok(self):
        self.chain_ok()
        self.prime("docs/plan.md")
        r = self.jobx("submit", "--chain", "docs/plan.md")
        self.assertEqual(r.returncode, 0, r.stderr)
        # Task 1, Task 2, Task 3 and its Allowed: line
        self.assertEqual(self.submitted(), [1001, 1002, 1003, 1004])
        self.assertNotIn("--dependency", self.script(1001))
        self.assertIn("#SBATCH --dependency=afterok:1001", self.script(1002))
        self.assertIn("#SBATCH --dependency=afterok:1002", self.script(1003))
        self.assertIn("#SBATCH --dependency=afterok:1003", self.script(1004))
        self.assertIn(f"--job-name={LANE}:3", self.script(1003))
        spec = json.loads((self.rulesdir / f"{self.key_of(1004)}.job.json").read_text())
        self.assertEqual((spec["kind"], spec["command"]), ("script", "rm -r out"))
        # the gate: begin in the task's first job, end in its last
        s3 = json.loads((self.rulesdir / f"{self.key_of(1003)}.job.json").read_text())
        self.assertEqual((s3["begin"], s3["end"]), (True, False))
        self.assertEqual((spec["begin"], spec["end"]), (False, True))
        # lanex-chain show takes no --lane (it reads the plan in the worktree it runs in; Task 9, the board)
        shows = [c for c in self.calls("lanex-chain") if c[0] == "show"]
        self.assertTrue(shows)
        self.assertTrue(all("--lane" not in c for c in shows), shows)
        # approved: nothing is held; the Ask: task's own gate stops it (lanex-chain begin, exit 5) and the owner's
        # answer is `jobx answer` (Task 8: lanex-chain answer needs the stop it records)
        self.assertEqual(self.holds(), [])

    def test_chain_not_approved_all_held(self):
        self.chain_ok(approved=False)
        r = self.jobx("submit", "--chain", "docs/plan.md")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(sorted(self.holds()), ["1001", "1002", "1003", "1004"])

    def test_chain_show_fails_nothing_submitted(self):
        self.rule("lanex-chain", "show", "", 2)
        r = self.jobx("submit", "--chain", "docs/plan.md")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.submitted(), [])

    # -- submit --script -------------------------------------------------------------------------------------
    def test_script_held(self):
        r = self.jobx("submit", "--script", "tools/hello.sh", "a", "b")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.submitted(), [1001])
        self.assertEqual(self.holds(), ["1001"])
        spec = json.loads((self.rulesdir / f"{self.key_of(1001)}.job.json").read_text())
        self.assertEqual((spec["kind"], spec["file"], spec["args"]), ("script", "tools/hello.sh", ["a", "b"]))
        self.assertEqual(len(spec["sha256"]), 64)
        self.assertNotIn("--licenses=session", self.script(1001))

    def test_script_outside_repo_or_not_on_main(self):
        outside = self.tmp / "evil.sh"
        outside.write_text("#!/bin/sh\n")
        (self.clone / "tools/local.sh").write_text("#!/bin/sh\n")
        for f in (str(outside), "../evil.sh", "tools/local.sh", "tools/missing.sh"):
            r = self.jobx("submit", "--script", f)
            self.assertEqual(r.returncode, 1, (f, r.stderr))
        self.assertEqual(self.submitted(), [])

    # -- inside and outside a job ----------------------------------------------------------------------------
    def test_refuses_inside_a_job(self):
        for args in (("submit", "docs/plan.md", "1"), ("approve", "1001", "--words", "yes"),
                     ("answer", "1001", "--words", "yes"), ("cancel", "1001", "--words", "no")):
            r = self.jobx(*args, job=777)
            self.assertEqual(r.returncode, 1, args)
            self.assertIn("inside a job", r.stderr)
        self.assertEqual(self.submitted(), [])

    def test_run_refuses_outside_a_job(self):
        self.jobx("submit", "docs/plan.md", "1")
        r = self.jobx("run", self.key_of(1001))
        self.assertEqual(r.returncode, 1)
        self.assertIn("SLURM_JOB_ID", r.stderr)

    # -- run -------------------------------------------------------------------------------------------------
    def submit_and_key(self, task, in_chain=True):
        if in_chain:
            self.chain_ok()
        r = self.jobx("submit", "docs/plan.md", task)
        self.assertEqual(r.returncode, 0, r.stderr)
        key = self.key_of(self.submitted()[0])
        self.clear_rec()
        self.rules.pop("lanex-chain", None)
        self.write_rules()
        return key

    def claude_ok(self, **extra):
        self.rule("claude", "", json.dumps({**RESULT, **extra}))

    def test_run_order_of_the_six_steps(self):
        key = self.submit_and_key("2")
        self.claude_ok()
        self.rule("lanex", "claim --any pool-b", "b-1\n")
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 0, r.stderr)
        seq = [line.split()[0] + " " + line.split()[1] for line in self.all_calls()
               if not line.startswith(("squeue", "scontrol show job", "lanex-chain status"))]
        self.assertEqual(seq, ["lanex claim", "lanex claim", "lanex-chain begin", "claude -p",
                               "lanex-chain end", "lanex release", "lanex release"])
        claims = self.calls("lanex")
        self.assertEqual(claims[0][:2], ["claim", "host-a"])
        self.assertEqual(claims[1][:3], ["claim", "--any", "pool-b"])
        self.assertEqual(sorted(c[1] for c in claims[2:]), ["b-1", "host-a"])
        # the worktree is the lane's, beside the clone, on its branch
        wt = self.repos / f"repo-{LANE}"
        env = [json.loads(line) for line in (self.rec / "claude.env").read_text().splitlines()]
        self.assertEqual(env[0]["cwd"], str(wt))
        self.assertFalse(env[0]["stdin_tty"])
        c = self.calls("claude")[0]
        for flag, value in (("--model", "opus"), ("--permission-mode", "auto"), ("--output-format", "json"),
                            ("--max-turns", "40"), ("--max-budget-usd", "8"),
                            ("--settings", str(self.rulesdir / f"{key}.json"))):
            self.assertEqual(c[c.index(flag) + 1], value, flag)
        self.assertIn("--session-id", c)
        message = c[c.index("-p") + 1]
        self.assertIn("judged work on a host", message)      # the task's text
        self.assertIn("lanex-chain stop", message)           # the wall sentence
        # nodes-2-3 Task 18 (job 87): an answered run ran the gate's Start: checks itself, denied, and stopped
        self.assertIn("The gate runs the task's Start:, Expect: and Judge lines", message)

    def test_run_result_and_ledger(self):
        key = self.submit_and_key("1")
        self.claude_ok(permission_denials=DENIED)        # outside a chain with a manifest a denial is recorded only
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 0, r.stderr)
        res = json.loads((self.state / "1001/result.json").read_text())
        c = self.calls("claude")[0]
        sid = c[c.index("--session-id") + 1]
        self.assertEqual(res["session_id"], sid)              # the id jobx made, written down
        self.assertEqual(res["total_cost_usd"], 0.21)
        self.assertEqual(res["num_turns"], 4)
        self.assertEqual(len(res["permission_denials"]), 1)
        self.assertEqual(res["exit"], 0)
        ledger = [json.loads(x) for x in (self.state / "ledger").read_text().splitlines()]
        self.assertEqual([(x["job"], x["cost"], x["booked"]) for x in ledger], [(1001, 0.21, 0.21)])

    def test_run_dirty_worktree_stops_before_begin(self):
        key = self.submit_and_key("1")
        wt = self.repos / f"repo-{LANE}"
        git("worktree", "add", "-q", "-b", LANE, str(wt), "origin/main", cwd=self.clone)
        (wt / "stray.txt").write_text("x")
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 1)
        self.assertIn("dirty", r.stderr)
        self.assertFalse(any(c[0] == "begin" for c in self.calls("lanex-chain")))
        self.assertEqual(self.calls("claude"), [])

    def test_run_held_claim_puts_the_job_back(self):
        key = self.submit_and_key("2")
        self.rule("lanex", "claim host-a", "host-a is held by other since 2026-12-10T10:00:00Z for work\n", 1)
        self.rule("squeue", "", "1002 afterok:1001(unfulfilled)\n1003 afterok:1002(unfulfilled)\n")
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 75, r.stderr)
        self.assertFalse(any(c[0] == "begin" for c in self.calls("lanex-chain")))
        self.assertEqual(self.calls("claude"), [])
        again = self.submitted()[-1]
        args = json.loads((self.rec / f"sbatch.{again}.args").read_text())
        self.assertIn("--begin=now+10minutes", args)
        comment = [a for a in args if a.startswith("--comment=")][0]
        self.assertIn("held by other", comment)
        self.assertIn(f"exec jobx run {key}", self.script(again))
        self.assertNotIn("requeue", " ".join(" ".join(c) for c in self.calls("scontrol")))
        # the job that waited on this one now waits on the new one; the other is left alone
        updates = [c for c in self.calls("scontrol") if c[:1] == ["update"]]
        self.assertEqual(updates, [["update", "JobId=1002", f"Dependency=afterok:{again}"]])

    def test_run_claims_released_on_a_begin_miss(self):
        key = self.submit_and_key("2")
        self.rule("lanex", "claim --any pool-b", "b-1\n")
        self.rule("lanex-chain", "begin", "", 1)
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.calls("claude"), [])
        self.assertEqual(sorted(c[1] for c in self.calls("lanex") if c[0] == "release"), ["b-1", "host-a"])

    def test_run_begin_exit_is_the_jobs(self):
        key = self.submit_and_key("1")
        self.rule("lanex-chain", "begin", "", 5)
        self.assertEqual(self.jobx("run", key, job=1001).returncode, 5)
        self.assertEqual(self.calls("claude"), [])

    def test_run_end_exit_is_the_jobs(self):
        key = self.submit_and_key("1")
        self.claude_ok()
        self.rule("lanex-chain", "end", "", 1)
        self.assertEqual(self.jobx("run", key, job=1001).returncode, 1)

    def test_run_end_judged_is_a_stop(self):
        key = self.submit_and_key("1")
        self.claude_ok()
        self.rule("lanex-chain", "end", "", 6)
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 1)
        stops = [c for c in self.calls("lanex-chain") if c[0] == "stop"]
        self.assertEqual(len(stops), 1)

    def test_run_killed_claude_end_still_called_and_booked_at_budget(self):
        key = self.submit_and_key("1")
        self.set_conf(seconds_per_minute=0.2)               # Limit: 10m is two seconds here
        self.rule("claude", "", "", 0, sleep=30)
        self.rule("lanex-chain", "end", "", 1)
        r = self.jobx("run", key, job=1001, timeout=40)
        self.assertEqual(r.returncode, 1)
        self.assertTrue(any(c[0] == "end" for c in self.calls("lanex-chain")))
        res = json.loads((self.state / "1001/result.json").read_text())
        self.assertTrue(res["killed"])
        self.assertIsNone(res["total_cost_usd"])
        self.assertTrue(res["session_id"])
        ledger = [json.loads(x) for x in (self.state / "ledger").read_text().splitlines()]
        self.assertEqual([(x["cost"], x["booked"]) for x in ledger], [(None, 2)])

    def test_run_no_json_and_no_end_is_a_miss(self):
        # claude printed nothing it could read and end gave no verdict (it could not run): a miss, not a pass
        key = self.submit_and_key("1")
        self.rule("claude", "", "not json", 0)
        self.rule("lanex-chain", "end", "", 3)
        self.assertNotEqual(self.jobx("run", key, job=1001).returncode, 0)

    def test_single_task_in_the_approved_chain_gets_the_gate(self):
        self.chain_ok()
        self.jobx("submit", "docs/plan.md", "1")
        spec = json.loads((self.rulesdir / f"{self.key_of(1001)}.job.json").read_text())
        self.assertEqual((spec["chain"], spec["begin"], spec["end"]), ("demo", True, True))

    def test_single_task_outside_a_chain_has_no_gate(self):
        # lanex-chain keeps no record for it (begin needs an approved chain): the run's own outcome is the job's
        key = self.submit_and_key("1", in_chain=False)
        spec = json.loads((self.rulesdir / f"{key}.job.json").read_text())
        self.assertEqual((spec["chain"], spec["begin"], spec["end"]), (None, False, False))
        # the run's own verdict, its last line, is the job's: pass, fail, or none (a miss: seen on the board,
        # job 15, a run that said "ending with an error" and exited 0 with is_error false)
        for n, (result, is_error, code) in enumerate([("done\n\nverdict: pass", False, 0),
                                                      ("verdict: pass", True, 1),
                                                      ("not done\nverdict: fail", False, 1),
                                                      ("ending with an error", False, 1)]):
            self.clear_rec()
            self.rules.pop("claude", None)
            self.claude_ok(result=result, is_error=is_error)
            r = self.jobx("run", key, job=1001 + n)
            self.assertEqual(r.returncode, code, (result, is_error, r.stderr))
            self.assertEqual(self.calls("lanex-chain"), [])
        message = self.calls("claude")[0][self.calls("claude")[0].index("-p") + 1]
        self.assertIn("test -f out/a", message)          # the run is told to check its Expect: lines itself
        self.assertIn("verdict: pass", message)
        self.assertIn("one by one", message)             # fixed: a compound command is denied as a whole
        # nodes-2-3 Task 17: a job appended a value to its step's text, the chain's fingerprint moved, the gate refused
        self.assertIn("Never change a task's text in the plan", message)

    def test_run_script_job(self):
        r = self.jobx("submit", "--script", "tools/hello.sh", "there")
        key = self.key_of(1001)
        self.clear_rec()
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("hello there", r.stdout)
        self.assertEqual(self.calls("claude"), [])
        self.assertEqual(self.calls("lanex-chain"), [])      # a script with no task passes no gate
        r = self.jobx("show", "1001")
        self.assertIn("result: exit 0, no model", r.stdout)
        self.assertNotIn("session None", r.stdout)

    # -- the place when origin/<lane> is all on main by content (plan 2026-12-13-jobx-place, Task 1) ----------
    def lane_rebase_merged(self, worktree_at="lane"):
        """origin/<lane> holds a commit, then main takes it rebased (other hash, same content) and one more; the
        lane's worktree is at the old lane head ("lane") or was moved to origin/main by hand ("main")."""
        seed = self.tmp / "seed"
        git("checkout", "-q", "-b", "lane-work", cwd=seed)
        (seed / "lane.txt").write_text("the lane's work\n")
        git("add", "lane.txt", cwd=seed)
        git("commit", "-qm", "lane work", cwd=seed)
        git("push", "-q", "origin", f"HEAD:refs/heads/{LANE}", cwd=seed)
        git("checkout", "-q", "main", cwd=seed)
        (seed / "other.txt").write_text("main moved\n")
        git("add", "other.txt", cwd=seed)
        git("commit", "-qm", "main moved first", cwd=seed)
        git("cherry-pick", "lane-work", cwd=seed)                       # the rebase-merge: the same patch, anew
        git("push", "-q", "origin", "HEAD:main", cwd=seed)
        git("fetch", "-q", "origin", cwd=self.clone)
        wt = self.repos / f"repo-{LANE}"
        git("worktree", "add", "-q", "--track", "-b", LANE, str(wt), f"origin/{LANE}", cwd=self.clone)
        git("config", "user.email", "t@example.org", cwd=wt)
        git("config", "user.name", "t", cwd=wt)
        if worktree_at == "main":
            git("reset", "-q", "--hard", "origin/main", cwd=wt)         # job 129's case: moved by hand
        return wt

    def head(self, ref, cwd):
        return subprocess.run(["git", "rev-parse", ref], cwd=cwd, capture_output=True, text=True,
                              check=True).stdout.strip()

    def test_place_lane_all_on_main_by_content_starts_from_main(self):
        wt = self.lane_rebase_merged("lane")
        key = self.submit_and_key("1")
        self.claude_ok()
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"origin/{LANE} is all on main by content; started from main", r.stdout)
        env = [json.loads(line) for line in (self.rec / "claude.env").read_text().splitlines()]
        self.assertEqual(env[0]["cwd"], str(wt))
        self.assertEqual(self.head("HEAD", wt), self.head("origin/main", wt))   # nothing committed: still main

    def test_place_lane_all_on_main_worktree_moved_to_main_by_hand(self):
        wt = self.lane_rebase_merged("main")
        key = self.submit_and_key("1")
        self.claude_ok()
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("not at origin", r.stderr)
        self.assertEqual(self.head("HEAD", wt), self.head("origin/main", wt))

    def test_place_lane_with_work_not_on_main_gets_main_merged_in(self):
        wt = self.lane_rebase_merged("lane")
        seed = self.tmp / "seed"
        git("checkout", "-q", "lane-work", cwd=seed)
        (seed / "more.txt").write_text("not on main\n")
        git("add", "more.txt", cwd=seed)
        git("commit", "-qm", "more lane work", cwd=seed)
        git("push", "-q", "origin", f"HEAD:refs/heads/{LANE}", cwd=seed)
        key = self.submit_and_key("1")
        self.claude_ok()
        # moved by hand to main, the lane is refused as before (not a fast-forward to origin/<lane>)
        git("reset", "-q", "--hard", "origin/main", cwd=wt)
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 1)
        self.assertIn(f"not at origin/{LANE}'s head", r.stderr)
        self.assertEqual(self.calls("claude"), [])
        git("reset", "-q", "--hard", f"origin/{LANE}", cwd=wt)
        self.clear_rec()
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 0, r.stderr)                     # origin/<lane>, then main merged in
        self.assertNotIn("all on main", r.stdout)
        self.assertTrue(self.is_ancestor(f"origin/{LANE}", "HEAD", wt))
        self.assertTrue(self.is_ancestor("origin/main", "HEAD", wt))    # the place holds main (job 418)
        self.assertIn(f"merged origin/main into {LANE}", r.stdout)

    def test_place_lane_all_on_main_but_a_local_commit_is_refused(self):
        wt = self.lane_rebase_merged("lane")
        (wt / "local.txt").write_text("never pushed\n")
        git("add", "local.txt", cwd=wt)
        git("commit", "-qm", "local work", cwd=wt)
        before = self.head("HEAD", wt)
        key = self.submit_and_key("1")
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 1)
        self.assertIn("not on main", r.stderr)
        self.assertEqual(self.head("HEAD", wt), before)                 # never lose work
        self.assertEqual(self.calls("claude"), [])

    def test_place_no_origin_lane_worktree_behind_main_moves_to_main(self):
        """The lane has no branch on origin (all its work on main, the branch deleted) and its worktree was left
        at an older commit: the run starts from origin/main's head, not the stale commit (2026-12-14)."""
        key = self.submit_and_key("1")
        wt = self.repos / f"repo-{LANE}"
        git("worktree", "add", "-q", "-b", LANE, str(wt), "origin/main", cwd=self.clone)   # at the old main
        seed = self.tmp / "seed"
        (seed / "newer.txt").write_text("main moved\n")
        git("add", "newer.txt", cwd=seed)
        git("commit", "-qm", "main moved", cwd=seed)
        git("push", "-q", "origin", "HEAD:main", cwd=seed)
        self.claude_ok()
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.head("HEAD", wt), self.head("origin/main", wt))
        self.assertTrue((wt / "newer.txt").exists())

    def run_that_commits(self, extra=""):
        self.rules.setdefault("claude", []).append(
            {"match": "", "out": json.dumps(RESULT), "rc": 0,
             "sh": extra + "echo run > run.txt && git add run.txt && git commit -qm 'the run'"})
        self.write_rules()

    def test_push_after_lane_all_on_main_deletes_the_stale_branch_so_lanex_merge_rebases_clean(self):
        """Choice: the stale origin/<lane> (all on main by content) is deleted, by lease, and the run's head pushed
        as a new branch; never forced. Not a `merge -s ours` of the stale head: its commits would stay reachable
        from the lane, and lanex merge's rebase replays them, a conflict once main changed their lines (the
        approvals lane, 2026-12-13). Here main changes the stale commit's line after the run, before the merge."""
        wt = self.lane_rebase_merged("lane")
        stale = self.head(f"origin/{LANE}", wt)
        main_at_start = self.head("origin/main", wt)
        key = self.submit_and_key("1")
        self.run_that_commits()
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"deleted the stale origin/{LANE} (all on main by content): exit 0", r.stdout)
        self.assertIn(f"pushed 1 commit(s) as a new origin/{LANE}: exit 0", r.stdout)
        git("fetch", "-q", "origin", cwd=wt)
        lane = self.head(f"origin/{LANE}", wt)
        self.assertEqual(lane, self.head("HEAD", wt))
        self.assertEqual(self.head(f"{lane}^", wt), main_at_start)          # the run's commit on main, alone
        anc = subprocess.run(["git", "merge-base", "--is-ancestor", stale, lane], cwd=wt)
        self.assertNotEqual(anc.returncode, 0)                              # the stale commits are gone from it
        # main changes the stale commit's line, then lanex merge's rebase (rebase_in: git rebase -q origin/main)
        seed = self.tmp / "seed"
        git("checkout", "-q", "main", cwd=seed)
        git("pull", "-q", "--ff-only", "origin", "main", cwd=seed)
        (seed / "lane.txt").write_text("the lane's work, changed on main\n")
        git("commit", "-qam", "main changes the lane's line", cwd=seed)
        git("push", "-q", "origin", "HEAD:main", cwd=seed)
        m = self.tmp / "merger"
        git("clone", "-q", "-b", LANE, str(self.tmp / "origin.git"), str(m), cwd=self.tmp)
        git("config", "user.email", "t@example.org", cwd=m)
        git("config", "user.name", "t", cwd=m)
        git("rebase", "-q", "origin/main", cwd=m)
        log = subprocess.run(["git", "log", "--format=%s", "origin/main..HEAD"], cwd=m, capture_output=True,
                             text=True, check=True).stdout.splitlines()
        self.assertEqual(log, ["the run"])
        self.assertEqual((m / "lane.txt").read_text(), "the lane's work, changed on main\n")
        self.assertEqual((m / "run.txt").read_text(), "run\n")

    def test_push_after_lane_all_on_main_but_origin_lane_moved_during_the_run_pushes_nothing(self):
        wt = self.lane_rebase_merged("lane")
        seed = self.tmp / "seed"
        key = self.submit_and_key("1")
        self.run_that_commits(
            f"git -C {seed} checkout -q lane-work && echo more > {seed}/more.txt && git -C {seed} add more.txt && "
            f"git -C {seed} commit -qm more && git -C {seed} push -q origin HEAD:refs/heads/{LANE} && ")
        r = self.jobx("run", key, job=1001)
        # push or fail (lane stability, 2026-12-16): a run whose commit stays only local is never a pass
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(f"origin/{LANE} moved during the run: nothing pushed", r.stdout)
        self.assertIn(f"the commit is only local: {self.head('HEAD', wt)} in {wt}", r.stderr)
        self.assertNotIn("deleted the stale", r.stdout)
        moved = self.head(f"refs/heads/lane-work", seed)
        git("fetch", "-q", "origin", cwd=wt)
        self.assertEqual(self.head(f"origin/{LANE}", wt), moved)              # untouched
        self.assertEqual((wt / "run.txt").read_text(), "run\n")             # the run's commit kept in the worktree

    def test_push_raced_by_the_lanes_own_push_fails_loudly(self):
        """Job 356 (2026-12-15): the run committed, the lane pushed to origin/<lane> meanwhile, the run's push was
        refused (not a fast-forward) and the job passed with its commit only on the runner; the next job failed
        at its start (the worktree diverged). Wanted: a non-zero exit and a line with the sha and the worktree."""
        seed = self.tmp / "seed"
        key = self.submit_and_key("1")
        self.run_that_commits(
            f"git -C {seed} checkout -q -b racer && echo race > {seed}/race.txt && git -C {seed} add race.txt && "
            f"git -C {seed} commit -qm race && git -C {seed} push -q origin HEAD:refs/heads/{LANE} && ")
        r = self.jobx("run", key, job=1001)
        wt = self.repos / f"repo-{LANE}"
        self.assertEqual(r.returncode, 1, r.stdout)
        sha = self.head("HEAD", wt)
        self.assertIn(f"the commit is only local: {sha} in {wt}", r.stderr)
        self.assertEqual(json.loads((self.state / "1001/result.json").read_text())["exit"], 1)
        git("fetch", "-q", "origin", cwd=wt)
        self.assertEqual(self.head(f"origin/{LANE}", wt), self.head("racer", seed))   # nothing forced
        self.assertEqual((wt / "run.txt").read_text(), "run\n")                     # the commit kept

    def test_push_verified_on_the_remote(self):
        key = self.submit_and_key("1")
        self.run_that_commits()
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        wt = self.repos / f"repo-{LANE}"
        sha = self.head("HEAD", wt)
        self.assertIn(f"origin/{LANE} holds {sha}", r.stdout)
        self.assertNotIn("only local", r.stderr)

    def test_push_refused_by_the_remote_fails_loudly(self):
        hook = self.tmp / "origin.git/hooks/pre-receive"
        hook.write_text("#!/bin/sh\necho refused by the remote >&2\nexit 1\n")
        hook.chmod(0o755)
        key = self.submit_and_key("1")
        self.run_that_commits()
        r = self.jobx("run", key, job=1001)
        wt = self.repos / f"repo-{LANE}"
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(f"the commit is only local: {self.head('HEAD', wt)} in {wt}", r.stderr)

    # -- the place holds main (lane jobx-base, 2026-12-18: job 418 ran 33 files behind main) ------------------
    def is_ancestor(self, a, b, cwd):
        return subprocess.run(["git", "merge-base", "--is-ancestor", a, b], cwd=cwd).returncode == 0

    def seed_commit(self, branch, path, text, msg, push_to=None):
        seed = self.tmp / "seed"
        git("checkout", "-q", branch, cwd=seed)
        (seed / path).parent.mkdir(parents=True, exist_ok=True)
        (seed / path).write_text(text)
        git("add", "-A", cwd=seed)
        git("commit", "-qm", msg, cwd=seed)
        git("push", "-q", "origin", f"HEAD:refs/heads/{push_to or branch}", cwd=seed)
        return self.head("HEAD", seed)

    def lane_on_main_by_tree(self):
        """Job 418's shape: origin/<lane> holds the lane's commit, main took its content in a commit of another
        patch (a cherry-pick whose conflict was resolved, or a hand merge): `git cherry` shows a `+`, yet merging
        origin/<lane> into main changes nothing. The worktree at origin/<lane>; main 1 commit further."""
        seed = self.tmp / "seed"
        git("checkout", "-q", "-b", "lane-work", cwd=seed)
        self.seed_commit("lane-work", "lane.txt", "the lane's work\n", "lane work", push_to=LANE)
        git("checkout", "-q", "main", cwd=seed)
        (seed / "lane.txt").write_text("the lane's work\n")
        (seed / "other.txt").write_text("main's own line in the same commit\n")
        git("add", "-A", cwd=seed)
        git("commit", "-qm", "the lane's work taken by hand, with more", cwd=seed)
        git("push", "-q", "origin", "HEAD:main", cwd=seed)
        self.seed_commit("main", "later.txt", "main moved on\n", "main moved on")
        git("fetch", "-q", "origin", cwd=self.clone)
        wt = self.repos / f"repo-{LANE}"
        git("worktree", "add", "-q", "--track", "-b", LANE, str(wt), f"origin/{LANE}", cwd=self.clone)
        cherry = subprocess.run(["git", "cherry", "origin/main", f"origin/{LANE}"], cwd=wt, capture_output=True,
                                text=True).stdout
        self.assertIn("+", cherry)                                      # the old test: not all on main
        return wt

    def test_place_lane_on_main_by_tree_starts_from_main(self):
        wt = self.lane_on_main_by_tree()
        key = self.submit_and_key("1")
        self.claude_ok()
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"origin/{LANE} is all on main by content; started from main", r.stdout)
        self.assertEqual(self.head("HEAD", wt), self.head("origin/main", wt))
        self.assertTrue((wt / "later.txt").exists())

    def test_push_after_lane_on_main_by_tree_replaces_the_stale_branch(self):
        wt = self.lane_on_main_by_tree()
        stale = self.head(f"origin/{LANE}", wt)
        key = self.submit_and_key("1")
        self.run_that_commits()
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"deleted the stale origin/{LANE} (all on main by content): exit 0", r.stdout)
        git("fetch", "-q", "origin", cwd=wt)
        self.assertEqual(self.head(f"origin/{LANE}", wt), self.head("HEAD", wt))
        self.assertFalse(self.is_ancestor(stale, f"origin/{LANE}", wt))

    def lane_behind_main(self, lane_text="the lane's own work\n", main_path="later.txt"):
        """origin/<lane> holds work not on main; main moved on since the lane branched off."""
        seed = self.tmp / "seed"
        git("checkout", "-q", "-b", "lane-work", cwd=seed)
        self.seed_commit("lane-work", "lane.txt", lane_text, "lane work", push_to=LANE)
        self.seed_commit("main", main_path, "main moved on\n", "main moved on")
        git("fetch", "-q", "origin", cwd=self.clone)
        wt = self.repos / f"repo-{LANE}"
        git("worktree", "add", "-q", "--track", "-b", LANE, str(wt), f"origin/{LANE}", cwd=self.clone)
        return wt

    def test_place_lane_behind_main_merges_main_in(self):
        """Choice: a lane with work of its own behind main gets origin/main merged in (a merge commit, never a
        rebase or a force), so the run sees main and the lane's work; the merge is pushed with the run's commits."""
        wt = self.lane_behind_main()
        key = self.submit_and_key("1")
        self.claude_ok()
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"merged origin/main into {LANE}", r.stdout)
        self.assertTrue((wt / "later.txt").exists() and (wt / "lane.txt").exists())
        git("fetch", "-q", "origin", cwd=wt)
        self.assertTrue(self.is_ancestor("origin/main", f"origin/{LANE}", wt))   # pushed: the next job starts there
        self.assertEqual(self.head(f"origin/{LANE}", wt), self.head("HEAD", wt))

    def test_place_lane_conflicting_with_main_is_refused(self):
        wt = self.lane_behind_main(main_path="lane.txt")                 # both write lane.txt
        before = self.head("HEAD", wt)
        key = self.submit_and_key_unchecked("1")
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(f"origin/{LANE} does not merge cleanly with origin/main", r.stderr)
        self.assertIn("lane.txt", r.stderr)
        self.assertIn(f"git merge origin/main", r.stderr)                 # says what to do
        self.assertEqual(self.head("HEAD", wt), before)
        st = subprocess.run(["git", "status", "--porcelain"], cwd=wt, capture_output=True, text=True).stdout
        self.assertEqual(st, "")                                          # the merge aborted, nothing left
        self.assertEqual(self.calls("claude"), [])
        self.assertTrue(any(c[:3] == ["state", LANE, "waiting"] for c in self.calls("lanex")))   # the owner told

    def submit_and_key_unchecked(self, task):
        """A key submitted while the place was fine; the lane goes wrong after (the run must check again)."""
        wt = self.repos / f"repo-{LANE}"
        seed = self.tmp / "seed"
        lane = self.head(f"origin/{LANE}", wt)
        main = self.head("origin/main", wt)
        # submit against a main that the lane merges into cleanly, then put main back
        git("push", "-q", "--force", "origin", f"{lane}:refs/heads/main", cwd=seed)
        key = self.submit_and_key(task)
        git("push", "-q", "--force", "origin", f"{main}:refs/heads/main", cwd=seed)
        return key

    def test_submit_refuses_a_lane_conflicting_with_main(self):
        self.lane_behind_main(main_path="lane.txt")
        self.chain_ok()
        r = self.jobx("submit", "docs/plan.md", "1")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(f"origin/{LANE} does not merge cleanly with origin/main", r.stderr)
        self.assertIn("nothing submitted", r.stderr)
        self.assertEqual(self.submitted(), [])

    def test_push_when_origin_lane_went_stale_during_the_run(self):
        """Jobs 415 and 417's shape: the run started at origin/<lane>; meanwhile a session pushed origin/<lane> and
        merged it to main. origin/<lane> is not in the run's head but all on main: deleted by lease, the run's head
        pushed as the new branch; nothing forced, nothing of the session's lost (it is on main)."""
        wt = self.lane_behind_main()
        seed = self.tmp / "seed"
        key = self.submit_and_key("1")
        self.run_that_commits(
            f"git -C {seed} checkout -q lane-work && echo s > {seed}/session.txt && git -C {seed} add -A && "
            f"git -C {seed} commit -qm session && git -C {seed} push -q origin HEAD:refs/heads/{LANE} && "
            f"git -C {seed} checkout -q main && git -C {seed} merge -q --no-edit lane-work && "
            f"git -C {seed} push -q origin HEAD:main && ")
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"deleted the stale origin/{LANE} (all on main by content): exit 0", r.stdout)
        git("fetch", "-q", "origin", cwd=wt)
        self.assertEqual(self.head(f"origin/{LANE}", wt), self.head("HEAD", wt))
        self.assertEqual((wt / "run.txt").read_text(), "run\n")

    def with_requirements(self, text="collections:\n  - name: community.general\n"):
        """main gets ansible/requirements.yml and an ignored ansible/collections/, as this repo has."""
        seed = self.tmp / "seed"
        (seed / "ansible").mkdir(exist_ok=True)
        (seed / "ansible/requirements.yml").write_text(text)
        (seed / ".gitignore").write_text("ansible/collections/\n")
        git("add", "-A", cwd=seed)
        git("commit", "-qm", "requirements", cwd=seed)
        git("push", "-q", "origin", "HEAD:main", cwd=seed)

    def test_run_installs_the_worktrees_collections_once(self):
        # node 3's Task 22 (2026-12-12): a lane's worktree on the board had no collections and a playbook stopped
        self.with_requirements()
        self.jobx("submit", "--script", "tools/hello.sh")
        key = self.key_of(1001)
        self.clear_rec()
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 0, r.stderr)
        calls = self.calls("ansible-galaxy")
        self.assertEqual(len(calls), 1, calls)
        self.assertEqual(calls[0][:4], ["collection", "install", "-r", "requirements.yml"])
        self.assertIn("./collections", calls[0])
        self.assertIn("collections", r.stdout)
        self.jobx("submit", "--script", "tools/hello.sh")
        key = self.key_of(self.submitted()[-1])
        self.clear_rec()
        r = self.jobx("run", key, job=1002)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.calls("ansible-galaxy"), [])        # the same requirements: not again

    def test_run_collections_again_after_a_bump(self):
        self.with_requirements()
        self.jobx("submit", "--script", "tools/hello.sh")
        self.jobx("run", self.key_of(1001), job=1001)
        self.with_requirements("collections:\n  - name: community.general\n    version: 9.9.9\n")
        # the worktree follows origin/<lane>: the bump reaches the lane's branch (as a merge of main would)
        git("push", "-q", "origin", f"HEAD:refs/heads/{LANE}", cwd=self.tmp / "seed")
        self.jobx("submit", "--script", "tools/hello.sh")
        key = self.key_of(self.submitted()[-1])
        self.clear_rec()
        r = self.jobx("run", key, job=1002)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(self.calls("ansible-galaxy")), 1)

    def test_run_collections_failing_stops_before_the_work(self):
        self.with_requirements()
        self.rule("ansible-galaxy", "install", "ERROR! no network\n", 1)
        self.jobx("submit", "--script", "tools/hello.sh")
        key = self.key_of(1001)
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 1)
        self.assertIn("collections", r.stderr)
        self.assertNotIn("hello", r.stdout)

    # -- the collections from a local copy (the settings' collections_store) ----------------------------------
    PINNED = ("---\ncollections:\n  # a comment\n  - name: community.general\n    version: 13.5.0\n"
              "  - name: https://example.org/roles.git   # by commit\n    type: git\n    version: " + "a" * 40 + "\n")

    def stored(self, fqcn, version, key=None, deps=None, files=None):
        """A built collection in the store, as `ansible-galaxy collection build` and tar leave it: MANIFEST.json
        (its version, dependencies and FILES.json's hash), FILES.json (every file's hash) and the files."""
        d = self.tmp / "store" / fqcn / (key or version)
        files = files or {"plugins/modules/m.py": f"# {fqcn} {version}\n"}
        entries = [{"name": str(x), "ftype": "dir", "chksum_type": None, "chksum_sha256": None, "format": 1}
                   for x in sorted({q for n in files for q in pathlib.PurePath(n).parents})]
        for name, text in files.items():
            f = d / name
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text)
            entries.append({"name": name, "ftype": "file", "chksum_type": "sha256",
                            "chksum_sha256": hashlib.sha256(text.encode()).hexdigest(), "format": 1})
        text = json.dumps({"files": entries, "format": 1})
        (d / "FILES.json").write_text(text)
        ns, name = fqcn.split(".")
        (d / "MANIFEST.json").write_text(json.dumps({
            "collection_info": {"namespace": ns, "name": name, "version": version, "dependencies": deps or {}},
            "file_manifest_file": {"name": "FILES.json", "chksum_sha256": hashlib.sha256(text.encode()).hexdigest()},
            "format": 1}))
        self.set_conf(collections_store=str(self.tmp / "store"))
        return d

    def run_script_job(self):
        """hello.sh submitted and run with the calls of the run alone: (the result, the worktree's collections)."""
        self.jobx("submit", "--script", "tools/hello.sh")
        job = self.submitted()[-1]
        self.clear_rec()
        return self.jobx("run", self.key_of(job), job=job), \
            self.repos / f"repo-{LANE}" / "ansible/collections/ansible_collections"

    def refused_by_the_store(self, *words):
        """No exact copy: refused before the work, the line naming <words>; Galaxy not asked, though it would answer;
        nothing left half made."""
        r, got = self.run_script_job()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        for w in words + ("no exact match", "nothing begun"):
            self.assertIn(w, r.stderr)
        self.assertNotIn("hello", r.stdout)
        self.assertFalse(got.exists())
        self.assertEqual(self.calls("ansible-galaxy"), [])

    def test_run_collections_from_the_store_with_galaxy_down(self):
        self.with_requirements(self.PINNED)
        self.stored("community.general", "13.5.0")
        self.stored("example.roles", "0.9.0", key="a" * 40)
        self.rule("ansible-galaxy", "install", "503\n", 1)
        r, got = self.run_script_job()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.calls("ansible-galaxy"), [])
        self.assertEqual((got / "community/general/plugins/modules/m.py").read_text(), "# community.general 13.5.0\n")
        self.assertTrue((got / "example/roles/MANIFEST.json").exists())
        self.assertIn("local copy", r.stdout)
        self.assertIn("hello", r.stdout)

    def test_run_collections_from_the_store_replace_what_was_there(self):
        self.with_requirements("collections:\n  - name: community.general\n    version: 1.0.0\n")
        self.stored("community.general", "1.0.0", files={"old.py": "old\n"})
        self.stored("community.general", "2.0.0")
        r, got = self.run_script_job()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((got / "community/general/old.py").exists())
        self.with_requirements("collections:\n  - name: community.general\n    version: 2.0.0\n")
        r, got = self.run_script_job()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse((got / "community/general/old.py").exists())
        self.assertTrue((got / "community/general/plugins/modules/m.py").exists())

    def test_run_collections_dependencies_come_from_the_store_too(self):
        self.with_requirements("collections:\n  - name: community.general\n    version: 13.5.0\n")
        self.stored("community.general", "13.5.0", deps={"community.filters": ">=1.0.0,<2.0.0"})
        self.stored("community.filters", "1.9.0")
        self.stored("community.filters", "1.10.0")
        self.stored("community.filters", "2.0.0")
        r, got = self.run_script_job()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((got / "community/filters/plugins/modules/m.py").read_text(), "# community.filters 1.10.0\n")
        self.assertIn("community.filters 1.10.0", r.stdout)        # requirements.yml does not name it: said
        self.assertEqual(self.calls("ansible-galaxy"), [])

    def test_run_collections_a_dependency_the_store_lacks(self):
        self.with_requirements("collections:\n  - name: community.general\n    version: 13.5.0\n")
        self.stored("community.general", "13.5.0", deps={"community.filters": ">=2.0.0"})
        self.stored("community.filters", "1.9.0")
        self.refused_by_the_store("community.filters >=2.0.0", "1.9.0")

    def test_run_collections_a_pinned_one_out_of_a_dependencys_range(self):
        self.with_requirements("collections:\n  - name: a.one\n    version: 1.0.0\n"
                               "  - name: a.two\n    version: 1.0.0\n")
        self.stored("a.one", "1.0.0", deps={"a.two": ">=2.0.0"})
        self.stored("a.two", "1.0.0")
        self.stored("a.two", "2.0.0")
        self.refused_by_the_store("a.one 1.0.0 needs a.two >=2.0.0", "pinned at 1.0.0")

    def test_run_collections_another_version_is_no_match(self):
        self.with_requirements("collections:\n  - name: community.general\n    version: 13.5.1\n")
        self.stored("community.general", "13.5.0")
        self.refused_by_the_store("community.general 13.5.1", "13.5.0")

    def test_run_collections_another_commit_is_no_match(self):
        self.with_requirements(self.PINNED)
        self.stored("community.general", "13.5.0")
        self.stored("example.roles", "0.9.0", key="b" * 40)
        self.refused_by_the_store("https://example.org/roles.git " + "a" * 40)

    def test_run_collections_a_changed_file_in_the_store_is_no_match(self):
        self.with_requirements("collections:\n  - name: community.general\n    version: 13.5.0\n")
        d = self.stored("community.general", "13.5.0")
        (d / "plugins/modules/m.py").write_text("changed\n")
        self.refused_by_the_store("community.general 13.5.0", "plugins/modules/m.py")

    def test_run_collections_a_file_more_or_less_in_the_store_is_no_match(self):
        self.with_requirements("collections:\n  - name: community.general\n    version: 13.5.0\n")
        d = self.stored("community.general", "13.5.0")
        (d / "plugins/extra.py").write_text("extra\n")
        self.refused_by_the_store("plugins/extra.py")
        (d / "plugins/extra.py").unlink()
        (d / "plugins/modules/m.py").unlink()
        self.clear_rec()
        r, _ = self.run_script_job()
        self.assertEqual(r.returncode, 1)
        self.assertIn("plugins/modules/m.py", r.stderr)

    def test_run_collections_a_folder_of_another_version_is_no_match(self):
        self.with_requirements("collections:\n  - name: community.general\n    version: 13.5.0\n")
        self.stored("community.general", "13.4.0", key="13.5.0")
        self.refused_by_the_store("community.general 13.5.0", "13.4.0")

    def test_run_collections_not_pinned_or_not_understood_is_no_match(self):
        for text, word in (("collections:\n  - name: community.general\n", "no version"),
                           ("collections:\n  - name: community.general\n    version: '>=13.0.0'\n", ">=13.0.0"),
                           ("collections:\n  - name: community.general\n    source: https://example.org\n"
                            "    version: 13.5.0\n", "source"),
                           ("collections:\n  - name: https://example.org/roles.git\n    type: git\n"
                            "    version: main\n", "main")):
            with self.subTest(word):
                self.tearDown()
                self.setUp()
                self.with_requirements(text)
                self.stored("community.general", "13.5.0")
                self.refused_by_the_store(word)

    def test_run_collections_refused_keeps_what_was_there(self):
        self.with_requirements("collections:\n  - name: community.general\n    version: 1.0.0\n")
        self.stored("community.general", "1.0.0")
        r, got = self.run_script_job()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.with_requirements("collections:\n  - name: community.general\n    version: 2.0.0\n")
        for _ in range(2):                                        # and again: a refusal is never taken for installed
            r, got = self.run_script_job()
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("community.general 2.0.0 is missing (there: 1.0.0)", r.stderr)
            self.assertEqual(self.calls("ansible-galaxy"), [])
            self.assertTrue((got / "community/general/MANIFEST.json").exists())

    def test_run_no_requirements_no_galaxy(self):
        self.jobx("submit", "--script", "tools/hello.sh")
        r = self.jobx("run", self.key_of(1001), job=1001)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.calls("ansible-galaxy"), [])

    def test_run_script_changed_since_submit(self):
        self.jobx("submit", "--script", "tools/hello.sh")
        key = self.key_of(1001)
        seed = self.tmp / "seed"
        (seed / "tools/hello.sh").write_text("#!/bin/sh\necho changed\n")
        git("commit", "-qam", "changed", cwd=seed)
        git("push", "-q", "origin", "HEAD:main", cwd=seed)
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 1)
        self.assertIn("changed", r.stderr)

    # -- queue, show ------------------------------------------------------------------------------------------
    SQUEUE = ("1001|demo-lane:1|RUNNING|None|session:1\n"
              "1002|demo-lane:2|PENDING|Licenses|session:1,opus:1\n"
              "1003|demo-lane:3|PENDING|JobHeldAdmin|session:1\n"
              "1004|demo-lane:3|PENDING|DependencyNeverSatisfied|\n")

    def test_queue_in_plain_words(self):
        self.chain_ok(approved=False)
        self.jobx("submit", "--chain", "docs/plan.md")
        self.rule("squeue", "", self.SQUEUE)
        r = self.jobx("queue", "--flat")
        self.assertEqual(r.returncode, 0, r.stderr)
        lines = r.stdout.splitlines()
        self.assertTrue(any("1002" in x and "opus" in x and "licence" in x for x in lines), r.stdout)
        self.assertTrue(any("1003" in x and "the owner" in x and "demo is not approved" in x for x in lines), r.stdout)
        self.assertTrue(any("1004" in x and "script" in x and "did not pass" in x for x in lines), r.stdout)

    def test_queue_needs_owner(self):
        self.chain_ok(approved=False)
        self.jobx("submit", "--chain", "docs/plan.md")
        self.rule("squeue", "", self.SQUEUE)
        r = self.jobx("queue", "--needs-lee", "--flat")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(r.stdout.splitlines()), 2, r.stdout)      # held, and stopped behind a miss
        self.assertIn("1003", r.stdout)
        self.assertIn("demo is not approved", r.stdout)

    def test_queue_needs_owner_is_the_same_list(self):
        # the rule file (public, no owner's name in it) says --needs-owner; --needs-lee stays, an older name
        self.chain_ok(approved=False)
        self.jobx("submit", "--chain", "docs/plan.md")
        self.rule("squeue", "", self.SQUEUE)
        lee = self.jobx("queue", "--needs-lee", "--flat")
        owner = self.jobx("queue", "--needs-owner", "--flat")
        self.assertEqual(owner.returncode, 0, owner.stderr)
        self.assertEqual(len(owner.stdout.splitlines()), 2, owner.stdout)
        self.assertEqual(owner.stdout, lee.stdout)

    # -- queue by chain (approvals plan Task 1, Part C) -----------------------------------------------------------
    READY = ['  approve all:        jobx approve demo --lane demo-lane --words "..."',
             '  approve through N:  jobx approve demo --lane demo-lane --through <1|2|3> --words "..."',
             '  approve the next:   jobx approve demo --lane demo-lane --next --words "..."',
             '  cancel:             jobx cancel demo --lane demo-lane --words "..."']

    def sq(self, *rows):
        self.rules["squeue"] = []
        self.rule("squeue", "", "".join(f"{j}|{LANE}:{t}|{st}|{why}|\n" for j, t, st, why in rows))

    def test_queue_groups_a_chain(self):
        self.chain_ok(approved=False)
        self.jobx("submit", "--chain", "docs/plan.md")
        self.sq((1001, 1, "PENDING", "JobHeldAdmin"), (1002, 2, "PENDING", "Dependency"),
                (1003, 3, "PENDING", "Dependency"), (1004, 3, "PENDING", "Dependency"))
        r = self.jobx("queue")
        self.assertEqual(r.returncode, 0, r.stderr)
        lines = r.stdout.splitlines()
        self.assertTrue(lines[0].startswith(
            "chain demo · lane demo-lane · docs/plan.md · 3 tasks · 0123456789ab · held: not approved"), lines[0])
        places = [next(i for i, x in enumerate(lines) if part in x)
                  for part in ("Task 3: remove the folder", "ASK: remove out/ now?", "$ rm -r out")]
        self.assertEqual(places, sorted(places), r.stdout)
        self.assertTrue(any(x.startswith("      1001  demo-lane:1") and "held for the owner" in x for x in lines),
                        r.stdout)
        for line in self.READY:
            self.assertIn(line, lines)

    def test_queue_after_a_range(self):
        self.chain_ok(approved=False)
        self.jobx("submit", "--chain", "docs/plan.md")
        self.sq((1003, 3, "PENDING", "JobHeldAdmin"), (1004, 3, "PENDING", "Dependency"))
        r = self.jobx("queue")
        lines = r.stdout.splitlines()
        self.assertTrue(lines[0].endswith("approved through Task 2: Task 3 waits"), lines[0])
        self.assertIn("  Task 1: not in the queue (passed or ended: jobx history)", lines)
        self.assertIn('  approve through N:  jobx approve demo --lane demo-lane --through <3> --words "..."', lines)

    def test_queue_stopped_chain(self):
        self.chain_submitted()
        self.sq((1003, 3, "PENDING", "DependencyNeverSatisfied"), (1004, 3, "PENDING", "Dependency"))
        r = self.jobx("queue")
        lines = r.stdout.splitlines()
        self.assertIn("stopped: the job before 1003 did not pass", lines[0])
        self.assertFalse(any(x.startswith("  approve") for x in lines), r.stdout)
        self.assertTrue(any("jobx answer 1002" in x for x in lines), r.stdout)
        self.assertTrue(any("jobx cancel demo" in x for x in lines), r.stdout)

    def test_queue_running_chain_has_no_ready_lines(self):
        self.chain_submitted()
        self.sq((1001, 1, "RUNNING", "None"), (1002, 2, "PENDING", "Dependency"),
                (1003, 3, "PENDING", "Dependency"), (1004, 3, "PENDING", "Dependency"))
        r = self.jobx("queue")
        lines = r.stdout.splitlines()
        self.assertTrue(lines[0].endswith("running"), lines[0])
        self.assertFalse(any(x.startswith("  approve") for x in lines), r.stdout)

    def test_queue_ignores_a_finished_run_of_the_same_chain(self):
        self.chain_ok(approved=False)
        self.jobx("submit", "--chain", "docs/plan.md")
        self.jobx("submit", "--chain", "docs/plan.md")
        self.sq((1005, 1, "PENDING", "JobHeldAdmin"), (1006, 2, "PENDING", "Dependency"),
                (1007, 3, "PENDING", "Dependency"), (1008, 3, "PENDING", "Dependency"))
        r = self.jobx("queue")
        self.assertEqual(sum(x.startswith("chain demo") for x in r.stdout.splitlines()), 1, r.stdout)
        self.assertNotIn("1001", r.stdout)

    def test_queue_single_jobs_as_today(self):
        self.chain_ok(approved=False)
        self.jobx("submit", "--chain", "docs/plan.md")
        self.jobx("submit", "--script", "tools/hello.sh")
        self.sq((1001, 1, "PENDING", "JobHeldAdmin"), (1002, 2, "PENDING", "Dependency"),
                (1003, 3, "PENDING", "Dependency"), (1004, 3, "PENDING", "Dependency"),
                (1005, "script", "PENDING", "JobHeldAdmin"))
        flat = [x for x in self.jobx("queue", "--flat").stdout.splitlines() if "1005" in x]
        grouped = [x for x in self.jobx("queue").stdout.splitlines() if "1005" in x]
        self.assertEqual(len(flat), 1)
        self.assertEqual(grouped, flat)

    def test_queue_needs_owner_grouped(self):
        self.chain_ok(approved=False)
        self.jobx("submit", "--chain", "docs/plan.md")
        self.jobx("submit", "--script", "tools/hello.sh")
        self.sq((1001, 1, "PENDING", "JobHeldAdmin"), (1002, 2, "PENDING", "Dependency"),
                (1003, 3, "PENDING", "Dependency"), (1004, 3, "PENDING", "Dependency"),
                (1005, "script", "RUNNING", "None"))
        r = self.jobx("queue", "--needs-owner")
        self.assertTrue(r.stdout.startswith("chain demo"), r.stdout)
        self.assertNotIn("1005", r.stdout)

    def test_show(self):
        key = self.submit_and_key("1")
        self.rule("squeue", "", "1001|demo-lane:1|PENDING|Licenses|session:1\n")
        r = self.jobx("show", "1001")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("write a file", r.stdout)          # the task
        self.assertIn("dontAsk", r.stdout)               # its rights
        self.assertIn("Bash(touch out/*)", r.stdout)
        self.assertIn("test -f out/a", r.stdout)         # its checks
        self.assertIn(key, r.stdout)
        self.claude_ok()
        self.jobx("run", key, job=1001)
        (self.state / "out").mkdir(exist_ok=True)
        (self.state / "out/1001.out").write_text("line one\nline two\n")
        r = self.jobx("show", "1001")
        self.assertIn("line two", r.stdout)              # its output so far
        self.assertIn("0.21", r.stdout)                  # its cost

    # == Task 8: approve, answer, cancel, history, the caps, the hooks ==========================================
    def held_in_squeue(self, *jobs, reason="JobHeldAdmin"):
        out = "".join(f"{j}|{LANE}:x|PENDING|{reason}|\n" for j in jobs)
        self.rule("squeue", "%i|%j", out)

    def releases(self):
        return [c[-1] for c in self.calls("sudo") if c[-2:-1] == ["release"]]

    def comments(self):
        return [c for c in self.calls("scontrol") if c[:1] == ["update"] and any(a.startswith("Comment=") for a in c)]

    def ledger_today(self, *booked):
        self.state.mkdir(exist_ok=True)
        day = datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%d")
        with open(self.state / "ledger", "a") as f:
            for i, b in enumerate(booked):
                f.write(json.dumps({"day": day, "job": 900 + i, "cost": b, "booked": b}) + "\n")

    def log_lines(self):
        p = self.tmp / "approvals.log"
        return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []

    def status(self, text):
        self.rules["lanex-chain"] = [r for r in self.rules.get("lanex-chain", []) if r["match"] != "status"]
        self.rule("lanex-chain", "status", text)

    def chain_held(self, *held, approved=False):
        self.chain_ok(approved=approved)
        self.jobx("submit", "--chain", "docs/plan.md")
        self.clear_rec()
        self.held_in_squeue(*held)

    def aid(self, job=1001):
        """The approval id (12) of a chain's job: since approvals Task 5 the comment and the log name it."""
        return json.loads((self.rulesdir / f"{self.key_of(job)}.job.json").read_text())["approval"][:12]

    def hook(self):
        d = self.tmp / "hooks"
        d.mkdir(exist_ok=True)
        h = d / "record"
        h.write_text(f"#!/bin/sh\ncat >> {self.tmp}/hooked\n")
        h.chmod(0o755)
        return self.tmp / "hooked"

    # -- approve ---------------------------------------------------------------------------------------------
    def test_approve_needs_words(self):
        self.jobx("submit", "--script", "tools/hello.sh")
        self.held_in_squeue(1001)
        for args in (("approve", "1001"), ("approve", "1001", "--words", "")):
            r = self.jobx(*args)
            self.assertEqual(r.returncode, 2, (args, r.stderr))
        self.assertEqual(self.releases(), [])

    def test_approve_a_job(self):
        self.jobx("submit", "--script", "tools/hello.sh")
        self.clear_rec()
        self.held_in_squeue(1001)
        r = self.jobx("approve", "1001", "--words", "Approve as is")
        self.assertEqual(r.returncode, 0, r.stderr)
        # the words in the job's comment first, then the release by the sudo rule, as the Slurm user
        seq = [x for x in self.all_calls() if x.startswith(("scontrol update", "sudo"))]
        self.assertIn("Approve as is", seq[0])
        self.assertTrue(seq[0].startswith("scontrol update JobId=1001 Comment="), seq)
        self.assertEqual([x for x in self.calls("sudo") if "tee" not in x][-1],     # then the approvals log's line
                         ["-n", "-u", "slurm", "scontrol", "release", "1001"])
        self.assertIn("$ sudo -n -u slurm scontrol release 1001", r.stdout)   # the Slurm line it ran
        self.assertIn("Approve as is", json.dumps(json.loads((self.state / "jobs/1001.json").read_text())))

    def test_approve_refuses_a_job_not_held(self):
        self.jobx("submit", "--script", "tools/hello.sh")
        self.rule("squeue", "%i|%j", f"1001|{LANE}:script|RUNNING|None|\n")
        r = self.jobx("approve", "1001", "--words", "yes")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual(self.releases(), [])

    def test_approve_a_job_of_an_unapproved_chain_is_the_chains(self):
        self.chain_ok(approved=False)
        self.jobx("submit", "--chain", "docs/plan.md")
        self.held_in_squeue(1001, 1002, 1003, 1004)
        r = self.jobx("approve", "1002", "--words", "yes")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("demo", r.stderr)                  # told to approve the chain
        self.assertEqual(self.releases(), [])

    def test_approve_a_chain(self):
        self.chain_ok(approved=False)
        self.jobx("submit", "--chain", "docs/plan.md")
        self.clear_rec()
        self.held_in_squeue(1001, 1002, 1003, 1004)
        r = self.jobx("approve", "demo", "--words", "Approve as is")
        self.assertEqual(r.returncode, 0, r.stderr)
        approve = [c for c in self.calls("lanex-chain") if c[0] == "approve"]
        self.assertEqual(approve, [["approve", "docs/plan.md", "demo", "--words", "Approve as is", "--lane", LANE]])
        self.assertEqual([c for c in self.calls("lanex-chain") if c[0] == "show"], [["show", "docs/plan.md", "demo"]])
        self.assertEqual(sorted(self.releases()), ["1001", "1002", "1003", "1004"])
        order = self.all_calls()
        first_release = min(i for i, x in enumerate(order) if x.startswith("sudo") and "release" in x)
        self.assertLess(max(i for i, x in enumerate(order) if x.startswith("lanex-chain approve")), first_release)
        self.assertEqual(len(self.comments()), 4)

    def test_approve_a_chain_whose_fingerprint_changed(self):
        self.chain_ok(approved=False)
        self.jobx("submit", "--chain", "docs/plan.md")
        self.clear_rec()
        self.rules["lanex-chain"] = [{"match": "show", "out": SHOW.replace("0123456789ab", "fedcba987654"),
                                      "rc": 0, "sleep": 0}]
        self.write_rules()
        self.held_in_squeue(1001, 1002, 1003, 1004)
        r = self.jobx("approve", "demo", "--words", "Approve as is")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("changed", r.stderr)
        self.assertFalse(any(c[0] == "approve" for c in self.calls("lanex-chain")))
        self.assertEqual(self.releases(), [])

    def test_approve_a_chain_lanex_chain_refuses(self):
        self.chain_ok(approved=False)
        self.jobx("submit", "--chain", "docs/plan.md")
        self.rules["lanex-chain"].insert(0, {"match": "approve", "out": "", "rc": 1, "sleep": 0})
        self.write_rules()
        self.held_in_squeue(1001, 1002, 1003, 1004)
        self.assertEqual(self.jobx("approve", "demo", "--words", "yes").returncode, 1)
        self.assertEqual(self.releases(), [])

    # -- approve --through / --next, the approvals log (approvals plan Task 1) -----------------------------------
    def lc_approves(self):
        return [c for c in self.calls("lanex-chain") if c[0] == "approve"]

    def test_approve_through(self):
        self.chain_held(1001, 1002, 1003, 1004)
        r = self.jobx("approve", "demo", "--through", "2", "--words", "the first two")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(sorted(self.releases()), ["1001", "1002"])
        self.assertEqual(self.lc_approves()[0][-4:], ["--lane", LANE, "--through", "2"])
        self.assertEqual(len(self.comments()), 2)
        for cm in self.comments():
            self.assertIn(f"the first two [demo 1-2 of 3, {self.aid()}, shell]", " ".join(cm))
        self.assertIn("Task 3 waits", r.stdout)
        self.assertIn(f"jobx approve demo --lane {LANE}", r.stdout)

    def test_approve_all_is_todays_call(self):
        self.chain_held(1001, 1002, 1003, 1004)
        r = self.jobx("approve", "demo", "--words", "yes")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.lc_approves(), [["approve", "docs/plan.md", "demo", "--words", "yes", "--lane", LANE]])
        self.assertEqual(len(self.releases()), 4)
        for cm in self.comments():
            self.assertIn(f"[demo 1-3 of 3, {self.aid()}, shell]", " ".join(cm))

    def test_approve_next(self):
        self.chain_held(1001, 1002, 1003, 1004)
        r = self.jobx("approve", "demo", "--next", "--words", "one")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.releases(), ["1001"])
        self.assertEqual(self.lc_approves()[0][-2:], ["--through", "1"])

    def test_approve_next_after_a_range(self):
        self.chain_held(1002, 1003, 1004)
        self.status("chain demo (docs/plan.md): running\napproved through Task 1 of 3\nTask 1: pass\nTask 2: open\n"
                    "Task 3: open\n")
        r = self.jobx("approve", "demo", "--next", "--words", "the second")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.releases(), ["1002"])
        self.assertEqual(self.lc_approves()[0][-2:], ["--through", "2"])

    def test_approve_through_takes_a_whole_task(self):
        self.chain_held(1001, 1002, 1003, 1004)
        r = self.jobx("approve", "demo", "--through", "3", "--words", "all")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(sorted(self.releases()), ["1001", "1002", "1003", "1004"])

    def test_approve_through_unknown_task(self):
        self.chain_held(1001, 1002, 1003, 1004)
        r = self.jobx("approve", "demo", "--through", "7", "--words", "x")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertEqual(self.releases(), [])
        self.assertEqual(self.lc_approves(), [])

    def test_approve_through_and_next_together(self):
        self.chain_held(1001, 1002, 1003, 1004)
        r = self.jobx("approve", "demo", "--through", "2", "--next", "--words", "x")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertEqual(self.releases(), [])

    def test_approve_through_on_a_job_id(self):
        self.jobx("submit", "--script", "tools/hello.sh")
        self.held_in_squeue(1001)
        r = self.jobx("approve", "1001", "--through", "2", "--words", "x")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertEqual(self.releases(), [])

    def test_approve_through_nothing_left(self):
        self.chain_held(1003, 1004)
        self.status("chain demo (docs/plan.md): running\napproved through Task 2 of 3\nTask 1: pass\nTask 2: pass\n"
                    "Task 3: open\n")
        r = self.jobx("approve", "demo", "--through", "2", "--words", "x")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("released already", r.stderr)
        self.assertEqual(self.releases(), [])

    def test_approve_through_again_releases_the_rest(self):
        self.chain_held(1002, 1003, 1004)
        self.status("chain demo (docs/plan.md): approved\napproved through Task 2 of 3\nTask 1: open\nTask 2: open\n"
                    "Task 3: open\n")
        r = self.jobx("approve", "demo", "--through", "2", "--words", "x")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.releases(), ["1002"])
        self.assertEqual(self.lc_approves(), [])

    def test_approve_writes_the_log(self):
        self.chain_held(1001, 1002, 1003, 1004)
        r = self.jobx("approve", "demo", "--through", "2", "--words", "the first two", "--via", "session:coord")
        self.assertEqual(r.returncode, 0, r.stderr)
        lines = self.log_lines()
        self.assertEqual(len(lines), 1, lines)
        e = lines[0]
        self.assertEqual((e["action"], e["via"], e["lane"], e["chain"], e["print"], e["tasks"], e["jobs"], e["words"]),
                         ("approve", "session:coord", LANE, "demo", self.aid(), ["1", "2"], [1001, 1002],
                          "the first two"))
        self.assertIsNone(e["from"])
        datetime.datetime.fromisoformat(e["at"])
        self.assertTrue(any("tee" in c and "-a" in c for c in self.calls("sudo")))

    def test_approve_a_job_writes_the_log(self):
        self.jobx("submit", "--script", "tools/hello.sh")
        self.clear_rec()
        self.held_in_squeue(1001)
        r = self.jobx("approve", "1001", "--words", "ok")
        self.assertEqual(r.returncode, 0, r.stderr)
        e = self.log_lines()
        self.assertEqual(len(e), 1, e)
        self.assertEqual((e[0]["chain"], e[0]["jobs"], e[0]["via"]), (None, [1001], "shell"))
        self.assertTrue(" ".join(self.comments()[-1]).endswith("[shell]"), self.comments())

    def test_cancel_writes_the_log(self):
        self.chain_submitted()
        self.rule("squeue", "%i|%j", "".join(f"{j}|{LANE}:x|PENDING|Dependency|\n" for j in (1002, 1003, 1004)))
        r = self.jobx("cancel", "demo", "--words", "not now")
        self.assertEqual(r.returncode, 0, r.stderr)
        e = self.log_lines()
        self.assertEqual(len(e), 1, e)
        self.assertEqual((e[0]["action"], e[0]["jobs"], e[0]["words"]), ("cancel", [1002, 1003, 1004], "not now"))

    def test_bad_via(self):
        self.chain_held(1001, 1002, 1003, 1004)
        r = self.jobx("approve", "demo", "--words", "x", "--via", "x y")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertEqual(self.releases(), [])

    def test_log_unwritable(self):
        self.chain_held(1001, 1002, 1003, 1004)
        self.rule("sudo", "tee", "", 1, err="Permission denied")
        r = self.jobx("approve", "demo", "--words", "yes")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertEqual(len(self.releases()), 4)
        self.assertIn("approvals log", r.stderr)

    def test_history_approvals(self):
        self.test_approve_through()
        r = self.jobx("history", "--approvals")
        self.assertEqual(r.returncode, 0, r.stderr)
        lines = r.stdout.splitlines()
        self.assertEqual(len(lines), 1, r.stdout)
        for part in ("approve", f"{LANE}:demo", "Tasks 1-2", self.aid(), "the first two"):
            self.assertIn(part, lines[0])
        self.assertEqual(self.calls("sacct"), [])

    def test_run_end_of_the_approved_range_tells_the_owner(self):
        hooked = self.hook()
        self.chain_ok()
        self.jobx("submit", "--chain", "docs/plan.md")
        key = self.key_of(1001)
        self.clear_rec()
        self.claude_ok()
        self.status("chain demo (docs/plan.md): running\napproved through Task 1 of 3\nTask 1: pass\nTask 2: open\n"
                    "Task 3: open\n")
        self.sq((1002, 2, "PENDING", "JobHeldAdmin"), (1003, 3, "PENDING", "Dependency"))
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("held 1002", hooked.read_text())
        states = [c for c in self.calls("lanex") if c[:1] == ["state"]]
        self.assertTrue(states and states[-1][1:3] == [LANE, "waiting"], self.calls("lanex"))
        self.assertIn("waits for the next approval", json.dumps(json.loads((self.state / "jobs/1002.json").read_text())))

    # -- Model: none (approvals plan Task 1, Part D) ---------------------------------------------------------------
    def test_model_none_has_no_claude_job(self):
        r = self.jobx("submit", "docs/plan.md", "7")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.submitted(), [1001, 1002])
        for j in (1001, 1002):
            spec = json.loads((self.rulesdir / f"{self.key_of(j)}.job.json").read_text())
            self.assertEqual(spec["kind"], "script")
            self.assertNotIn("--licenses", self.script(j))
        self.assertEqual(sorted(self.holds()), ["1001", "1002"])
        self.assertIn("#SBATCH --dependency=afterok:1001", self.script(1002))

    def test_model_none_in_a_chain_opens_and_closes_the_gate(self):
        self.rule("lanex-chain", "show", "chain solo of docs/plan.md: 1 segments, fingerprint aaaaaaaaaaaa\n"
                                         "Task 7: scripts only  none  needs nothing  limit 5m\n")
        self.rule("lanex-chain", "status", "chain solo (docs/plan.md): approved\nTask 7: open\n")
        self.prime("docs/plan.md", "solo")
        r = self.jobx("submit", "--chain", "docs/plan.md", "solo")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.submitted(), [1001, 1002])
        s1 = json.loads((self.rulesdir / f"{self.key_of(1001)}.job.json").read_text())
        s2 = json.loads((self.rulesdir / f"{self.key_of(1002)}.job.json").read_text())
        self.assertEqual((s1["begin"], s1["end"]), (True, False))
        self.assertEqual((s2["begin"], s2["end"]), (False, True))
        self.assertEqual(self.holds(), [])

    def test_model_none_without_allowed(self):
        r = self.jobx("submit", "docs/plan.md", "8")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("Model: none", r.stderr)
        self.assertIn("Allowed:", r.stderr)
        self.assertEqual(self.submitted(), [])

    def test_model_none_with_run_lines(self):
        r = self.jobx("submit", "docs/plan.md", "9")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertEqual(self.submitted(), [])

    # -- the final review's findings (approvals Task 1) --------------------------------------------------------
    def test_approve_range_reads_the_task_from_the_rules_not_the_index(self):
        self.chain_held(1001, 1002, 1003, 1004)
        idx = json.loads((self.state / "jobs/1004.json").read_text())
        idx["task"] = "1"                                 # a job rewrote another's index (the user's file)
        (self.state / "jobs/1004.json").write_text(json.dumps(idx))
        r = self.jobx("approve", "demo", "--next", "--words", "one")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.releases(), ["1001"])

    def test_approve_a_half_release_still_logs_what_went(self):
        self.chain_held(1001, 1002, 1003, 1004)
        self.rule("sudo", "release 1002", "", 1, err="boom")
        r = self.jobx("approve", "demo", "--words", "yes")
        self.assertEqual(r.returncode, 3, r.stderr)
        e = self.log_lines()
        self.assertEqual(len(e), 1, e)
        self.assertEqual(e[0]["jobs"], [1001])

    def test_run_end_of_the_range_after_an_answer(self):
        hooked = self.hook()
        self.chain_ok()
        self.jobx("submit", "--chain", "docs/plan.md")
        self.clear_rec()
        self.ended(1001)
        self.rule("lanex-chain", "answer", "Task 1: answered, begin 1 may run again\n")
        self.jobx("answer", "1001", "--words", "again")            # 1005, Task 1 anew; 1002 waits on it
        key = self.key_of(1005)
        self.clear_rec()
        self.claude_ok()
        self.status("chain demo (docs/plan.md): running\napproved through Task 1 of 3\nTask 1: pass\nTask 2: open\n"
                    "Task 3: open\n")
        self.sq((1002, 2, "PENDING", "JobHeldAdmin"), (1003, 3, "PENDING", "Dependency"))
        r = self.jobx("run", key, job=1005)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("held 1002", hooked.read_text())
        self.assertTrue(any(c[:3] == ["state", LANE, "waiting"] for c in self.calls("lanex")), self.calls("lanex"))

    def test_submit_a_chain_approved_part_way_holds_the_rest(self):
        self.chain_ok()
        self.status("chain demo (docs/plan.md): approved\napproved through Task 1 of 3\nTask 1: open\nTask 2: open\n"
                    "Task 3: open\n")
        self.prime("docs/plan.md")
        r = self.jobx("submit", "--chain", "docs/plan.md")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(sorted(self.holds()), ["1002", "1003", "1004"])
        spec = json.loads((self.rulesdir / f"{self.key_of(1002)}.job.json").read_text())
        self.assertEqual(spec["hold"], "chain")

    def test_cancel_runs_lanex_chain_cancel_before_the_log(self):
        self.chain_submitted()
        self.rule("squeue", "%i|%j", "".join(f"{j}|{LANE}:x|PENDING|Dependency|\n" for j in (1002, 1003, 1004)))
        self.rule("sudo", "tee", "", 1, err="Permission denied")
        r = self.jobx("cancel", "demo", "--words", "drop it")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertIn(["cancel", "--words", "drop it", "--chain", "demo", "--lane", LANE], self.calls("lanex-chain"))

    def test_via_with_a_newline_refused(self):
        self.chain_held(1001, 1002, 1003, 1004)
        r = self.jobx("approve", "demo", "--words", "x", "--via", "shell\n")
        self.assertEqual(r.returncode, 2, r.stderr)

    # -- inside a job, by the cgroup too -----------------------------------------------------------------------
    def test_refuses_inside_a_job_by_its_cgroup(self):
        # SLURM_JOB_ID unset (env -u) is not enough: the process is still in the job's cgroup
        self.jobx("submit", "--script", "tools/hello.sh")
        (self.tmp / "cgroup").write_text("0::/system.slice/host_slurmstepd.scope/job_77/step_0/user/task_0\n")
        self.held_in_squeue(1001)
        for args in (("approve", "1001", "--words", "yes"), ("answer", "1001", "--words", "yes"),
                     ("cancel", "1001", "--words", "no"), ("submit", "--script", "tools/hello.sh")):
            r = self.jobx(*args)
            self.assertEqual(r.returncode, 1, args)
            self.assertIn("inside a job", r.stderr)
        self.assertEqual(self.releases(), [])

    # -- answer ----------------------------------------------------------------------------------------------
    def chain_submitted(self):
        self.chain_ok()
        self.prime("docs/plan.md")
        r = self.jobx("submit", "--chain", "docs/plan.md")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.clear_rec()

    def test_answer_before_begin_job_anew_with_the_gate(self):
        self.chain_submitted()
        self.ended(1002)
        self.rule("lanex-chain", "answer", "Task 2: answered, begin 2 may run again\n")
        self.rule("squeue", "PENDING", "1003 afterok:1002(failed)\n1004 afterok:1003(unfulfilled)\n")
        r = self.jobx("answer", "1002", "--words", "the bench is free now")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(["answer", "2", "--words", "the bench is free now", "--lane", LANE], self.calls("lanex-chain"))
        new = self.submitted()[-1]
        self.assertEqual(new, 1005)
        spec = json.loads((self.rulesdir / f"{self.key_of(new)}.job.json").read_text())
        self.assertEqual((spec["task"], spec["kind"], spec["begin"]), ("2", "claude", True))
        self.assertNotIn("--dependency", self.script(new))
        self.assertNotIn("--hold", self.script(new))
        updates = [c for c in self.calls("scontrol") if c[:1] == ["update"] and any("Dependency" in a for a in c)]
        self.assertEqual(updates, [["update", "JobId=1003", "Dependency=afterok:1005"]])

    def test_answer_after_begin_job_anew_without_begin(self):
        self.chain_submitted()
        self.ended(1002)
        self.rule("lanex-chain", "answer", "Task 2: answered, the limit counts anew until 23:59Z\n")
        r = self.jobx("answer", "1002", "--words", "go on")
        self.assertEqual(r.returncode, 0, r.stderr)
        spec = json.loads((self.rulesdir / f"{self.key_of(self.submitted()[-1])}.job.json").read_text())
        self.assertEqual((spec["begin"], spec["end"]), (False, True))      # the segment is begun already

    def test_answer_to_an_answer(self):
        # nodes-2-3 Task 18: job 87 was itself an answer (its script <key>.<stamp>.sh, no <key>.sh); answering it
        # read <key>.sh and failed after lanex-chain had taken the answer, with nothing submitted
        self.chain_submitted()
        self.ended(1002)
        self.rule("lanex-chain", "answer", "Task 2: answered, the limit counts anew until 23:59Z\n")
        r = self.jobx("answer", "1002", "--words", "go on")
        self.assertEqual(r.returncode, 0, r.stderr)
        first = self.submitted()[-1]
        self.ended(first)
        r = self.jobx("answer", str(first), "--words", "once more")
        self.assertEqual(r.returncode, 0, r.stderr)
        second = self.submitted()[-1]
        self.assertNotEqual(second, first)
        self.assertIn("go on", json.dumps(json.loads((self.rulesdir / f"{self.key_of(first)}.job.json").read_text())))
        self.assertNotIn("--dependency", self.script(second))

    def test_answer_accept_no_new_job(self):
        self.chain_submitted()
        self.ended(1002)
        self.rule("lanex-chain", "answer", "Task 2 passed (accepted by the owner)\n")
        self.rule("squeue", "PENDING", "1003 afterok:1002(failed)\n1004 afterok:1003(unfulfilled)\n")
        before = self.submitted()
        r = self.jobx("answer", "1002", "--words", "fine as it is", "--accept")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(["answer", "2", "--words", "fine as it is", "--accept", "--lane", LANE],
                      self.calls("lanex-chain"))
        self.assertEqual(self.submitted(), before)
        updates = [c for c in self.calls("scontrol") if c[:1] == ["update"] and any("Dependency" in a for a in c)]
        self.assertEqual(updates, [["update", "JobId=1003", "Dependency="]])

    def test_answer_refused_by_lanex_chain_nothing_submitted(self):
        self.chain_submitted()
        self.ended(1002)
        self.rule("lanex-chain", "answer", "", 1)
        before = self.submitted()
        self.assertEqual(self.jobx("answer", "1002", "--words", "x").returncode, 1)
        self.assertEqual(self.submitted(), before)

    def test_answer_needs_words_and_a_known_job(self):
        self.chain_submitted()
        self.assertEqual(self.jobx("answer", "1002").returncode, 2)
        self.assertEqual(self.jobx("answer", "4242", "--words", "x").returncode, 2)

    def test_answer_outside_a_chain(self):
        self.jobx("submit", "docs/plan.md", "1")              # no chain: no gate, nothing for lanex-chain
        self.clear_rec()
        self.ended(1001)
        r = self.jobx("answer", "1001", "--words", "try again")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([c for c in self.calls("lanex-chain") if c[0] == "answer"], [])
        self.assertEqual(self.submitted()[-1], 1002)

    # -- cancel ----------------------------------------------------------------------------------------------
    def test_cancel_a_job(self):
        self.jobx("submit", "--script", "tools/hello.sh")
        self.assertEqual(self.jobx("cancel", "1001").returncode, 2)          # no words
        r = self.jobx("cancel", "1001", "--words", "not now")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.calls("scancel"), [["1001"]])
        self.assertIn("$ scancel 1001", r.stdout)
        self.assertIn("not now", (self.state / "jobs/1001.json").read_text())

    def test_cancel_a_chain(self):
        self.chain_submitted()
        self.rule("squeue", "%i|%j", "".join(f"{j}|{LANE}:x|PENDING|Dependency|\n" for j in (1002, 1003, 1004)))
        r = self.jobx("cancel", "demo", "--words", "drop it")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(sorted(c[0] for c in self.calls("scancel")), ["1002", "1003", "1004"])
        self.assertIn(["cancel", "--words", "drop it", "--chain", "demo", "--lane", LANE], self.calls("lanex-chain"))

    def test_cancel_of_a_chain_the_lane_no_longer_holds_cancels_nothing(self):
        # found 2026-12-13: `jobx cancel proof` a second time closed the lane's running `proof-broken`
        self.chain_submitted()
        self.rule("squeue", "%i|%j", "")                       # nothing of the chain is queued any more
        self.rule("lanex-chain", "cancel", "", 1, err="lanex-chain: the lane's chain is other, not demo: nothing cancelled")
        r = self.jobx("cancel", "demo", "--words", "again")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual(self.calls("scancel"), [])
        self.assertIn("the lane's chain is other", r.stdout + r.stderr)
        self.assertEqual(self.log_lines(), [])                 # nothing was cancelled: no approvals line
        self.assertIn(["cancel", "--words", "again", "--chain", "demo", "--lane", LANE], self.calls("lanex-chain"))

    # -- history ---------------------------------------------------------------------------------------------
    def test_history(self):
        key = self.submit_and_key("1", in_chain=False)
        self.claude_ok(result="done\nverdict: pass")
        self.jobx("run", key, job=1001)
        self.rule("sacct", "", f"1001|{LANE}:1|COMPLETED|0:0|00:00:11|2026-12-10T22:00:00|\n"
                               f"1002|{LANE}:script|FAILED|1:0|00:00:01|2026-12-10T22:05:00|\n")
        r = self.jobx("history")
        self.assertEqual(r.returncode, 0, r.stderr)
        line = [x for x in r.stdout.splitlines() if "1001" in x][0]
        self.assertIn("0.21", line)
        self.assertIn("pass", line)
        self.assertIn("sonnet", line)
        self.assertTrue(any("1002" in x and "failed" in x.lower() for x in r.stdout.splitlines()), r.stdout)
        self.jobx("history", "--day")
        starts = [c[c.index("-S") + 1] for c in self.calls("sacct") if "-S" in c]
        self.assertEqual(len(starts), 2)
        self.assertNotEqual(starts[0], starts[1])

    def test_history_start_in_the_display_zone(self):
        # sacct's Start is the machine's zone (UTC here); the display zone is Eastern unless display_tz says otherwise
        self.jobx("submit", "--script", "tools/hello.sh")
        self.rule("sacct", "", f"1001|{LANE}:script|COMPLETED|0:0|00:00:01|2026-12-10T22:05:00|\n")
        old = os.environ.get("TZ")
        os.environ["TZ"] = "UTC"
        try:
            r = self.jobx("history")
            self.assertIn("2026-12-10T17:05", r.stdout)
            conf = json.loads(self.conf.read_text())
            conf["display_tz"] = "UTC"
            self.conf.write_text(json.dumps(conf))
            r = self.jobx("history")
            self.assertIn("2026-12-10T22:05", r.stdout)
        finally:
            if old is None:
                os.environ.pop("TZ", None)
            else:
                os.environ["TZ"] = old

    def test_history_shows_the_owners_words(self):
        # sacct keeps no comment unless AccountingStoreFlags=job_comment (seen on the board): jobx's index has them
        self.jobx("submit", "--script", "tools/hello.sh")
        self.held_in_squeue(1001)
        self.jobx("approve", "1001", "--words", "Approve as is")
        self.rule("sacct", "", f"1001|{LANE}:script|COMPLETED|0:0|00:00:01|2026-12-10T22:05:00|\n")
        r = self.jobx("history")
        self.assertIn("approved: Approve as is", r.stdout)

    # -- the ledger and the day's cap ------------------------------------------------------------------------
    def test_ledger_a_job_once(self):
        key = self.submit_and_key("1", in_chain=False)
        self.claude_ok(result="verdict: pass")
        self.jobx("run", key, job=1001)
        self.jobx("run", key, job=1001)                      # the same job id again: not booked twice
        ledger = [json.loads(x) for x in (self.state / "ledger").read_text().splitlines()]
        self.assertEqual([x["job"] for x in ledger], [1001])

    def test_cap_counts_a_job_once(self):
        # 30 booked twice for one job is 30, under the cap of 40: not held
        self.state.mkdir(exist_ok=True)
        day = datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%d")
        (self.state / "ledger").write_text(
            "".join(json.dumps({"day": day, "job": 5, "cost": 30, "booked": 30}) + "\n" for _ in range(2)))
        self.jobx("submit", "docs/plan.md", "1")
        self.assertEqual(self.holds(), [])

    def test_cap_submit_holds_nothing(self):
        # the owner's edit of question 5: the day's cap only warns; submit no longer holds for it
        self.ledger_today(25, 16)                            # 41 of 40 today
        self.chain_ok()
        self.prime("docs/plan.md")
        r = self.jobx("submit", "--chain", "docs/plan.md")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.holds(), [])
        args = json.loads((self.rec / "sbatch.1001.args").read_text())
        self.assertFalse(any("cap" in a.lower() for a in args), args)

    def test_cap_yesterdays_spend_does_not_count(self):
        self.state.mkdir(exist_ok=True)
        (self.state / "ledger").write_text(json.dumps({"day": "2000-01-01", "job": 1, "cost": 99, "booked": 99}) + "\n")
        self.jobx("submit", "docs/plan.md", "1")
        self.assertEqual(self.holds(), [])

    def next_utc_day_local(self):
        d = datetime.datetime.now(datetime.UTC).date() + datetime.timedelta(days=1)
        t = datetime.datetime(d.year, d.month, d.day, tzinfo=datetime.UTC).astimezone()
        return t.strftime("%Y-%m-%dT%H:%M:%S")

    def test_cap_run_runs_the_job_and_warns_once_a_day(self):
        hooked = self.hook()
        key = self.submit_and_key("1", in_chain=False)
        self.ledger_today(40)
        self.claude_ok(result="verdict: pass")
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 0, r.stderr)           # nothing held, nothing put back
        self.assertEqual(len(self.calls("claude")), 1)
        day = datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%d")
        self.assertEqual(hooked.read_text(), f"cap {day} $40.21 of $40\n")
        asked = json.loads((self.state / "cap-asked").read_text())
        self.assertEqual((asked["day"], asked["booked"], asked["cap"]), (day, 40.21, 40))
        self.jobx("run", key, job=1002)                       # once that UTC day
        self.assertEqual(len(hooked.read_text().splitlines()), 1)
        self.rule("squeue", "", "")
        for flag in ("--needs-owner", "--needs-lee"):
            q = self.jobx("queue", flag)
            self.assertIn("the plan paid $40.42 of jobs today (cap $40): pause the plan's jobs until tomorrow?",
                          q.stdout)
            self.assertIn('jobx pause --words', q.stdout)
        self.assertNotIn("pause", self.jobx("queue").stdout)

    def test_cap_sums_the_plans_lines_only(self):
        hooked = self.hook()
        key = self.submit_and_key("1", in_chain=False)
        self.state.mkdir(exist_ok=True)
        day = datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%d")
        (self.state / "ledger").write_text(json.dumps({"day": day, "job": 5, "cost": 60, "booked": 60,
                                                       "paid": "credit"}) + "\n")
        self.claude_ok(result="verdict: pass")
        self.assertEqual(self.jobx("run", key, job=1001).returncode, 0)
        self.assertFalse(hooked.exists())
        self.assertFalse((self.state / "cap-asked").exists())

    def test_cap_run_leaves_script_jobs(self):
        self.ledger_today(50)
        self.jobx("submit", "--script", "tools/hello.sh", "there")
        key = self.key_of(1001)
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("hello there", r.stdout)

    # -- the usage limit -------------------------------------------------------------------------------------
    def test_usage_limit_is_a_stop_with_the_reset(self):
        key = self.submit_and_key("1")
        reset = int(datetime.datetime.now(datetime.UTC).timestamp()) + 3600
        self.claude_ok(is_error=True, result=f"Claude AI usage limit reached|{reset}", total_cost_usd=0.01)
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 1, r.stderr)
        res = json.loads((self.state / "1001/result.json").read_text())
        when = datetime.datetime.fromtimestamp(reset, datetime.UTC).strftime("%Y-%m-%dT%H:%M")
        self.assertTrue(any("usage limit" in x and when in x for x in res["steps"]), res["steps"])
        self.assertFalse(any(c[0] == "end" for c in self.calls("lanex-chain")))        # a stop, not a verdict
        stops = [c for c in self.calls("lanex-chain") if c[0] == "stop"]
        self.assertEqual(len(stops), 1)
        self.assertIn(when, stops[0][1])
        # the next claude job not yet begun waits for the reset
        self.clear_rec()
        r = self.jobx("run", key, job=1002)
        self.assertEqual(r.returncode, 75, r.stderr)
        self.assertEqual(self.calls("claude"), [])
        args = json.loads((self.rec / f"sbatch.{self.submitted()[-1]}.args").read_text())
        local = datetime.datetime.fromtimestamp(reset, datetime.UTC).astimezone().strftime("%Y-%m-%dT%H:%M:%S")
        self.assertIn(f"--begin={local}", args)

    def test_usage_limit_in_words(self):
        key = self.submit_and_key("1", in_chain=False)
        self.claude_ok(is_error=True, result="You've hit your limit · resets 3pm (UTC)")
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 1, r.stderr)
        res = json.loads((self.state / "1001/result.json").read_text())
        self.assertTrue(any("usage limit" in x and "3pm" in x for x in res["steps"]), res["steps"])

    # == jobs on the API credit, the run's side (the lab's credit plan, Task 7) ===================================
    CREDIT_RUN = {"key_helper": "/opt/x/key-helper", "reserve": ["credit-reserve", "--via", "admin"],
                  "settle": ["credit-settle"], "exhausted": ["credit-exhausted"], "models": ["sonnet"],
                  "timeout_seconds": 3, "refusal_words": ["credit balance is too low"]}

    def credit_key(self, task="1", *flags, in_chain=True, **block):
        self.set_conf(credit={**self.CREDIT_RUN, **block})
        if in_chain:
            self.chain_ok()
        r = self.jobx("submit", "docs/plan.md", task, *flags)
        self.assertEqual(r.returncode, 0, r.stderr)
        key = self.key_of(self.submitted()[-1])
        self.clear_rec()
        self.rules.pop("lanex-chain", None)
        self.write_rules()
        return key

    def settings_of(self, call):
        return call[call.index("--settings") + 1]

    def seq(self):
        return [line.split()[0] + (" " + line.split()[1] if line.split()[0].startswith("lanex") else "")
                for line in self.all_calls()
                if not line.startswith(("squeue", "scontrol show job", "sudo", "lanex-chain status"))]

    def ledger(self):
        return [json.loads(x) for x in (self.state / "ledger").read_text().splitlines()]

    def test_credit_reserve_between_the_claims_and_the_gate(self):
        key = self.credit_key("2", "--credit")
        self.rule("lanex", "claim --any pool-b", "b-1\n")
        self.rule("credit-reserve", "", "r-17\n")
        self.claude_ok()
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.seq(), ["lanex claim", "lanex claim", "credit-reserve", "lanex-chain begin", "claude",
                                      "credit-settle", "lanex-chain end", "lanex release", "lanex release"])
        self.assertEqual(self.calls("credit-reserve"),
                         [["--via", "admin", "jobs", "8.00", "--what", f"{LANE}:2#1001", "--model", "opus",
                           "--asked"]])
        self.assertEqual(self.settings_of(self.calls("claude")[0]), str(self.rulesdir / f"{key}.credit.json"))
        self.assertIn("paid by the credit (reservation r-17, $8.00 held)", r.stdout)
        self.assertEqual(self.calls("credit-settle"),
                         [["r-17", "0.2100", "--model", "opus", "--what", f"{LANE}:2#1001"]])
        res = json.loads((self.state / "1001/result.json").read_text())
        self.assertEqual(res["paid"], [{"paid": "credit", "cost": 0.21}])

    def test_credit_who_is_tried(self):
        self.push_plan(PLAN + "\n### Task 7: opus asks\n\nModel: opus · Needs: nothing · Limit: 5m\nCredit: yes\n")
        cases = [((), "1", False, ["--model", "sonnet", "--default"]),     # sonnet in credit.models
                 ((), "2", False, None),                                  # opus, default, try_all off
                 (("--credit",), "2", False, ["--model", "opus", "--asked"]),
                 ((), "7", False, ["--model", "opus", "--asked"]),         # Credit: yes
                 (("--plan",), "1", False, None),
                 ((), "2", True, ["--model", "opus", "--default"]),        # try_all: the ledger decides
                 (("--plan",), "2", True, None)]
        for flags, task, try_all, want in cases:
            self.rules = {}
            self.write_rules()
            key = self.credit_key(task, *flags, in_chain=False, try_all=try_all)
            self.rule("lanex", "claim --any pool-b", "b-1\n")
            self.rule("credit-reserve", "", "r-1\n")
            self.claude_ok()
            self.jobx("run", key, job=1001)
            got = self.calls("credit-reserve")
            if want is None:
                self.assertEqual(got, [], (flags, task, try_all))
                self.assertTrue(self.settings_of(self.calls("claude")[0]).endswith(f"{key}.json"))
            else:
                self.assertEqual(got[0][-3:], want, (flags, task, try_all))

    def test_credit_refused_reserve_runs_on_the_plan(self):
        cases = [(dict(rc=6, err="labx-credit: the pot is spent ($1.20 left)\n"),
                  "the credit can't pay (labx-credit: the pot is spent ($1.20 left)): on the plan"),
                 (dict(rc=5, err="labx-credit: the key expired on 2026-12-27: labx-credit newkey\n"),
                  "the key expired on 2026-12-27: on the plan"),
                 (dict(rc=7, err="labx-credit: not on the credit by the rule\n"), None),
                 (dict(rc=255, err="ssh: connect to host admin: No route to host\n"),
                  "the credit's ledger can't be reached (exit 255: ssh: connect to host admin: No route to host): "
                  "on the plan"),
                 (dict(rc=0, out="", err=""), "the credit's ledger can't be reached (no reservation id): on the plan"),
                 (dict(sleep=6, out="r-9\n"), "the credit's ledger can't be reached (timed out after 3 s): on the plan")]
        for kw, line in cases:
            self.rules = {}
            self.write_rules()
            key = self.credit_key("1", in_chain=False)
            self.rule("credit-reserve", "", **kw)
            self.claude_ok(result="verdict: pass")
            r = self.jobx("run", key, job=1001)
            self.assertEqual(r.returncode, 0, (kw, r.stderr))
            self.assertTrue(self.settings_of(self.calls("claude")[0]).endswith(f"{key}.json"), kw)
            self.assertEqual(self.calls("credit-settle"), [], kw)
            if line:
                self.assertIn(line, r.stdout, kw)
            else:
                self.assertNotIn("on the plan", r.stdout, kw)       # 7 says nothing
            self.assertNotIn("paid by the credit", r.stdout)
            res = json.loads((self.state / "1001/result.json").read_text())
            self.assertEqual(res["paid"], [{"paid": "plan", "cost": 0.21}], kw)
            (self.state / "ledger").unlink()

    def test_credit_a_job_put_back_for_a_claim_reserved_nothing(self):
        key = self.credit_key("2", "--credit")
        self.rule("lanex", "claim host-a", "host-a is held by other\n", 1)
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 75, r.stderr)
        self.assertEqual(self.calls("credit-reserve"), [])

    def test_credit_gate_refused_after_the_reserve_settles_it_at_nothing(self):
        key = self.credit_key("1")
        self.rule("credit-reserve", "", "r-3\n")
        self.rule("lanex-chain", "begin", "", 5)
        self.assertEqual(self.jobx("run", key, job=1001).returncode, 5)
        self.assertEqual(self.calls("claude"), [])
        self.assertEqual(self.calls("credit-settle"), [["r-3", "0.0000", "--model", "sonnet", "--what",
                                                        f"{LANE}:1#1001"]])

    def test_run_refuses_anthropic_variables(self):
        key = self.credit_key("1")
        r = self.jobx("run", key, job=1001, env_extra={"ANTHROPIC_BASE_URL": "http://x"})
        self.assertEqual(r.returncode, 1)
        self.assertIn("ANTHROPIC_", r.stderr)
        self.assertNotIn("http://x", r.stderr)
        self.assertEqual([c for c in self.all_calls() if not c.startswith("scontrol show job")], [])
        self.set_conf(credit=None)                         # with no credit block too: a run is never given one
        r = self.jobx("run", key, job=1001, env_extra={"ANTHROPIC_API_KEY": "sk-secret"})
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("sk-secret", r.stderr + r.stdout)
        self.assertEqual(self.calls("claude"), [])

    def test_credit_killed_run_settled_at_its_budget(self):
        key = self.credit_key("1")
        self.set_conf(seconds_per_minute=0.2)
        self.rule("credit-reserve", "", "r-4\n")
        self.rule("claude", "", "", 0, sleep=30)
        self.rule("lanex-chain", "end", "", 1)
        self.jobx("run", key, job=1001, timeout=40)
        self.assertEqual(self.calls("credit-settle"), [["r-4", "2.0000", "--model", "sonnet", "--what",
                                                        f"{LANE}:1#1001"]])
        self.assertEqual([(x["paid"], x["booked"]) for x in self.ledger()], [("credit", 2)])

    def test_credit_a_failed_settle_is_kept_and_settled_before_the_next_reserve(self):
        key = self.credit_key("1", in_chain=False)
        self.rule("credit-reserve", "", "r-5\n")
        self.rule("credit-settle", "", "", 255, err="ssh: timeout\n")
        self.claude_ok(result="verdict: pass")
        self.assertEqual(self.jobx("run", key, job=1001).returncode, 0)
        kept = [json.loads(x) for x in (self.state / "credit-unsettled").read_text().splitlines()]
        self.assertEqual([(x["id"], x["usd"], x["model"]) for x in kept], [("r-5", "0.2100", "sonnet")])
        self.rules["credit-settle"] = []
        self.rules["credit-reserve"] = [{"match": "", "out": "r-6\n", "rc": 0}]
        self.write_rules()
        self.clear_rec()
        self.assertEqual(self.jobx("run", key, job=1002).returncode, 0)
        self.assertEqual(self.seq()[:3], ["credit-settle", "credit-reserve", "claude"])
        self.assertEqual(self.calls("credit-settle")[0][:2], ["r-5", "0.2100"])
        self.assertEqual((self.state / "credit-unsettled").read_text().strip(), "")
        # an id the ledger has settled already (exit 2) is not kept for ever
        (self.state / "credit-unsettled").write_text(json.dumps({"id": "r-1", "usd": "1.0000", "model": "sonnet",
                                                                 "what": "x"}) + "\n")
        self.rules["credit-settle"] = [{"match": "r-1", "err": "reservation r-1 is already settled\n", "rc": 2}]
        self.write_rules()
        self.jobx("run", key, job=1003)
        self.assertEqual((self.state / "credit-unsettled").read_text().strip(), "")

    REFUSED_MONEY = {"is_error": True, "subtype": "success", "num_turns": 2, "total_cost_usd": 0.05,
                     "api_error_status": 400, "api_error_type": "invalid_request_error",
                     "result": "Credit balance is too low to access the Anthropic API"}
    REFUSED_KEY = {"is_error": True, "subtype": "success", "num_turns": 0, "total_cost_usd": 0,
                   "api_error_status": 401, "api_error_type": "authentication_error",
                   "result": "Invalid API key · Fix external API key"}

    def refusal_then(self, first, second):
        self.rule("claude", "credit.json", json.dumps({**RESULT, **first}))
        self.rule("claude", "", json.dumps({**RESULT, **second}))

    def test_credit_refused_for_money_goes_on_on_the_plan_by_resume(self):
        key = self.credit_key("1", in_chain=False)
        self.rule("credit-reserve", "", "r-7\n")
        self.refusal_then(self.REFUSED_MONEY, {"total_cost_usd": 0.30, "result": "verdict: pass"})
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 0, r.stderr)
        first, second = self.calls("claude")
        sid = first[first.index("--session-id") + 1]
        self.assertEqual(second[second.index("--resume") + 1], sid)
        self.assertEqual(second[second.index("-p") + 1], "go on with the task")
        self.assertTrue(self.settings_of(second).endswith(f"{key}.json"))
        self.assertNotIn("--session-id", second)
        self.assertEqual(self.calls("credit-settle")[0][:2], ["r-7", "0.0500"])
        self.assertEqual(self.calls("credit-exhausted"), [["Credit balance is too low to access the Anthropic API"]])
        self.assertEqual([(x["paid"], x["booked"]) for x in self.ledger()], [("credit", 0.05), ("plan", 0.25)])
        res = json.loads((self.state / "1001/result.json").read_text())
        self.assertEqual(res["paid"], [{"paid": "credit", "cost": 0.05}, {"paid": "plan", "cost": 0.25}])
        self.assertEqual(res["total_cost_usd"], 0.30)
        self.assertIn("refused", r.stdout)

    def test_credit_refused_for_the_key_from_the_start_no_exhausted(self):
        key = self.credit_key("1", in_chain=False)
        self.rule("credit-reserve", "", "r-8\n")
        self.refusal_then(self.REFUSED_KEY, {"total_cost_usd": 0.40, "result": "verdict: pass"})
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 0, r.stderr)
        first, second = self.calls("claude")
        self.assertNotIn("--resume", second)
        self.assertIn("write a file", second[second.index("-p") + 1])            # the task's message again
        self.assertNotEqual(second[second.index("--session-id") + 1], first[first.index("--session-id") + 1])
        self.assertEqual(self.calls("credit-exhausted"), [])
        self.assertEqual(self.calls("credit-settle")[0][:2], ["r-8", "0.0000"])
        self.assertEqual([(x["paid"], x["booked"]) for x in self.ledger()], [("credit", 0), ("plan", 0.40)])
        self.assertIn("key", r.stdout)

    def test_credit_a_second_refusal_is_a_miss(self):
        key = self.credit_key("1", in_chain=False)
        self.rule("credit-reserve", "", "r-9\n")
        self.refusal_then(self.REFUSED_MONEY, self.REFUSED_KEY)
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(len(self.calls("claude")), 2)

    def limit_ahead(self, minutes=60):
        self.state.mkdir(exist_ok=True)
        until = datetime.datetime.now(datetime.UTC).replace(microsecond=0) + datetime.timedelta(minutes=minutes)
        (self.state / "limit").write_text(json.dumps({"until": until.isoformat(), "reset": "x", "job": 1}))
        return until

    def test_credit_refused_while_the_plans_limit_stands_puts_the_job_back(self):
        key = self.credit_key("1", in_chain=False)
        until = self.limit_ahead()
        self.rule("credit-reserve", "", "r-10\n")
        self.refusal_then(self.REFUSED_KEY, {"result": "verdict: pass"})
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 75, r.stderr)
        self.assertEqual(len(self.calls("claude")), 1)
        args = json.loads((self.rec / f"sbatch.{self.submitted()[-1]}.args").read_text())
        self.assertIn(f"--begin={until.astimezone().strftime('%Y-%m-%dT%H:%M:%S')}", args)

    def test_credit_job_does_not_wait_for_the_plans_limit(self):
        key = self.credit_key("1", in_chain=False)
        self.limit_ahead()
        self.rule("credit-reserve", "", "r-11\n")
        self.claude_ok(result="verdict: pass")
        self.assertEqual(self.jobx("run", key, job=1001).returncode, 0)
        self.assertEqual(len(self.calls("claude")), 1)
        # an opus job that wanted the plan still waits
        self.rules = {}
        self.write_rules()
        key = self.credit_key("2", in_chain=False)
        self.limit_ahead()
        r = self.jobx("run", key, job=1002)
        self.assertEqual(r.returncode, 75, r.stderr)
        self.assertEqual(self.calls("credit-reserve"), [])
        self.assertEqual(self.calls("claude"), [])

    def test_credit_show_and_history_say_who_paid(self):
        key = self.credit_key("1", in_chain=False)
        self.rule("credit-reserve", "", "r-12\n")
        self.claude_ok(result="verdict: pass", total_cost_usd=0.15)
        self.jobx("run", key, job=1001)
        self.jobx("submit", "--script", "tools/hello.sh")       # index the job as jobx's
        (self.state / "jobs/1001.json").write_text(json.dumps({"job": 1001, "key": key, "kind": "claude",
                                                                "model": "sonnet", "lane": LANE}))
        self.rule("sacct", "-j 1001", "1001|demo-lane:1|COMPLETED|0:0|00:01:00||\n")
        self.rule("sacct", "-S", "1001|demo-lane:1|COMPLETED|0:0|00:01:00|2026-12-12T10:00:00|\n")
        self.assertIn("$0.15 credit", self.jobx("show", "1001").stdout)
        self.assertIn("$0.15 credit", self.jobx("history").stdout)

    def test_no_credit_block_runs_as_today(self):
        key = self.submit_and_key("2")                         # no credit block in the settings
        self.rule("lanex", "claim --any pool-b", "b-1\n")
        self.claude_ok()
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.seq(), ["lanex claim", "lanex claim", "lanex-chain begin", "claude",
                                      "lanex-chain end", "lanex release", "lanex release"])
        self.assertTrue(self.settings_of(self.calls("claude")[0]).endswith(f"{key}.json"))
        self.assertNotIn("credit", r.stdout)
        self.assertNotIn("on the plan", r.stdout)

    # -- the reviewer's findings (Task 7 Step 3) ---------------------------------------------------------------
    def test_credit_words_through_ssh_are_quoted(self):
        # ssh joins its arguments and the far shell parses them again: jobx's own words go quoted
        key = self.credit_key("1", in_chain=False, settle=["ssh", "admin", "labx-credit", "settle"],
                              exhausted=["ssh", "admin", "labx-credit", "exhausted"])
        self.rule("credit-reserve", "", "r-20\n")
        line = "Credit balance is too low; $(touch /tmp/x) it's"
        self.refusal_then({**self.REFUSED_MONEY, "result": line}, {"result": "verdict: pass"})
        self.jobx("run", key, job=1001)
        ssh = self.calls("ssh")
        exhausted = [c for c in ssh if c[:3] == ["admin", "labx-credit", "exhausted"]]
        self.assertEqual(exhausted, [["admin", "labx-credit", "exhausted", shlex.quote(line)]])
        settle = [c for c in ssh if c[:3] == ["admin", "labx-credit", "settle"]][0]
        self.assertEqual(settle[settle.index("--error") + 1], shlex.quote(line))

    def test_credit_kept_settle_dropped_only_for_the_ledgers_words(self):
        key = self.credit_key("1", in_chain=False)
        self.state.mkdir(exist_ok=True)
        good = {"id": "r-1", "usd": "1.0000", "model": "sonnet", "what": "x:1#5"}
        bad = {"id": "r-2; rm -rf ~", "usd": "1", "model": "sonnet", "what": "x"}
        (self.state / "credit-unsettled").write_text(json.dumps(good) + "\n" + json.dumps(bad) + "\n")
        self.rule("credit-settle", "r-1", "", 2, err="usage: labx-credit settle <id> <usd>\n")
        self.rule("credit-reserve", "", "r-21\n")
        self.claude_ok(result="verdict: pass")
        self.jobx("run", key, job=1001)
        self.assertFalse(any("rm -rf" in " ".join(c) for c in self.calls("credit-settle")))
        kept = [json.loads(x) for x in (self.state / "credit-unsettled").read_text().splitlines()]
        self.assertEqual([x["id"] for x in kept], ["r-1"])

    def test_credit_change_over_waits_for_the_owners_pause(self):
        key = self.credit_key("1", in_chain=False)
        self.jobx("pause", "--words", "pause", "--until", "2999-01-01T12:00Z")
        self.clear_rec()
        self.rule("credit-reserve", "", "r-22\n")
        self.refusal_then(self.REFUSED_KEY, {"result": "verdict: pass"})
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 75, r.stderr)
        self.assertEqual(len(self.calls("claude")), 1)

    def test_credit_run_with_a_limit_text_leaves_the_plans_jobs(self):
        key = self.credit_key("1", in_chain=False)
        self.rule("credit-reserve", "", "r-23\n")
        self.claude_ok(is_error=True, result="API Error: rate limit reached")
        self.jobx("run", key, job=1001)
        self.assertFalse((self.state / "limit").exists())

    # -- the pause (past the plan's day cap, the owner's choice) ---------------------------------------------
    def test_pause_and_resume(self):
        for args in (("pause",), ("pause", "--words", ""), ("resume",)):
            self.assertEqual(self.jobx(*args).returncode, 2, args)
        r = self.jobx("pause", "--words", "yes pause them")
        self.assertEqual(r.returncode, 0, r.stderr)
        d = json.loads((self.state / "pause").read_text())
        midnight = (datetime.datetime.now(datetime.UTC) + datetime.timedelta(days=1)).replace(
            hour=0, minute=0, second=0, microsecond=0)
        self.assertEqual(datetime.datetime.fromisoformat(d["until"]), midnight)
        self.assertEqual(d["words"], "yes pause them")
        self.assertTrue(any(x.get("pause") and x.get("words") == "yes pause them" for x in self.ledger()))
        r = self.jobx("resume", "--words", "go on")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse((self.state / "pause").exists())
        self.assertTrue(any(x.get("resume") and x.get("words") == "go on" for x in self.ledger()))
        r = self.jobx("pause", "--words", "till noon", "--until", "2999-01-01T12:00Z")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads((self.state / "pause").read_text())["until"], "2999-01-01T12:00:00+00:00")
        self.assertEqual(self.jobx("pause", "--words", "x", "--until", "2000-01-01T00:00Z").returncode, 2)

    def test_pause_and_resume_refused_inside_a_job(self):
        for args in (("pause", "--words", "x"), ("resume", "--words", "x")):
            r = self.jobx(*args, job=5)
            self.assertEqual(r.returncode, 1, args)
        self.assertFalse((self.state / "pause").exists())

    def test_paused_plan_job_put_back_credit_and_script_jobs_run(self):
        self.jobx("pause", "--words", "pause", "--until", "2999-01-01T12:00Z")
        key = self.credit_key("2", in_chain=False)               # opus on the plan
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 75, r.stderr)
        self.assertEqual(self.calls("claude"), [])
        args = json.loads((self.rec / f"sbatch.{self.submitted()[-1]}.args").read_text())
        local = datetime.datetime(2999, 1, 1, 12, tzinfo=datetime.UTC).astimezone().strftime("%Y-%m-%dT%H:%M:%S")
        self.assertIn(f"--begin={local}", args)
        self.assertIn("pause", [a for a in args if a.startswith("--comment=")][0])
        key = self.credit_key("1", in_chain=False)               # sonnet on the credit runs
        self.rule("credit-reserve", "", "r-13\n")
        self.claude_ok(result="verdict: pass")
        self.assertEqual(self.jobx("run", key, job=1002).returncode, 0)
        self.jobx("submit", "--script", "tools/hello.sh", "there")
        r = self.jobx("run", self.key_of(self.submitted()[-1]), job=1003)
        self.assertEqual(r.returncode, 0, r.stderr)

    # -- the hooks -------------------------------------------------------------------------------------------
    def test_hooks_held_stop_and_chain_end(self):
        hooked = self.hook()
        key = self.submit_and_key("1")                       # an approved chain's task: not held, no line
        self.assertFalse(hooked.exists())
        self.claude_ok()
        self.rule("lanex-chain", "end", "", 1)
        self.jobx("run", key, job=1002)
        self.assertTrue(hooked.read_text().startswith("stop 1002 "), hooked.read_text())
        hooked.unlink()
        self.rules["lanex-chain"] = [{"match": "end", "out": "chain demo done: 3 segments passed\n", "rc": 0,
                                      "sleep": 0}]
        self.write_rules()
        self.jobx("run", key, job=1003)
        self.assertTrue(hooked.read_text().startswith("chain-end 1003 "), hooked.read_text())
        hooked.unlink()
        self.jobx("submit", "--script", "tools/hello.sh")
        self.assertTrue(hooked.read_text().startswith("held 1002 "), hooked.read_text())
        self.assertEqual(len(hooked.read_text().splitlines()), 1)

    def test_hooks_folder_empty_or_missing_is_fine(self):
        self.jobx("submit", "--script", "tools/hello.sh")
        (self.tmp / "hooks").mkdir()
        r = self.jobx("submit", "--script", "tools/hello.sh")
        self.assertEqual(r.returncode, 0, r.stderr)

    # == Task 8 Step 3: the reviewer's ways round the fence, and its bugs ======================================
    def push_plan(self, text, path="docs/plan.md"):
        seed = self.tmp / "seed"
        (seed / path).write_text(text)
        git("commit", "-qam", "plan changed", cwd=seed)
        git("push", "-q", "origin", "HEAD:main", cwd=seed)

    def ended(self, job, state="FAILED", code="1:0"):
        self.rule("sacct", f"-j {job}", f"{state}|{code}\n")

    def test_run_refuses_another_jobs_key(self):
        # a job runs `jobx run <a held job's key>` under its own SLURM_JOB_ID: the key is not this job's
        self.jobx("submit", "--script", "tools/hello.sh", "held")
        key = self.key_of(1001)
        self.clear_rec()
        self.rule("scontrol", "show job 555", "JobId=555 JobState=RUNNING Command=/etc/jobx/rules/other-key.sh\n")
        r = self.jobx("run", key, job=555)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertNotIn("hello held", r.stdout)
        self.assertFalse((self.state / "555").exists())

    def test_run_line_wrappers_and_wide_patterns_refused(self):
        for line in ("`scontrol:*`", "`/usr/bin/scontrol *`", "`bash *`", "`bash -c *`", "`sh *`", "`env *`",
                     "`python3 *`", "`xargs *`", "`ssh *`", "`timeout 5 sudo *`", "`FOO=1 scontrol *`",
                     "`jobx run *`", "`lanex-chain *`", "`Bash( sudo *)`", "`Write(//etc/jobx/**)`",
                     "`Edit(/etc/**)`", "`Agent(*)`", "`*`", "`Bash(*)`"):
            self.push_plan(PLAN + f"\n### Task 7: wide\n\nModel: sonnet · Needs: nothing · Limit: 5m\nRun: {line}\n")
            r = self.jobx("submit", "docs/plan.md", "7")
            self.assertEqual(r.returncode, 1, (line, r.stderr))
        self.assertEqual(self.submitted(), [])
        # a plain narrow line still goes
        self.push_plan(PLAN + "\n### Task 7: narrow\n\nModel: sonnet · Needs: nothing · Limit: 5m\nRun: `make test`\n"
                       "Run: `Edit(./docs/**)`\n")
        self.assertEqual(self.jobx("submit", "docs/plan.md", "7").returncode, 0)

    def test_run_keeps_project_settings_out(self):
        key = self.submit_and_key("1")
        self.claude_ok()
        self.jobx("run", key, job=1001)
        c = self.calls("claude")[0]
        self.assertEqual(c[c.index("--setting-sources") + 1], "user")

    def test_chain_submit_refuses_a_worktree_plan_unlike_mains(self):
        self.chain_ok()
        wt = self.repos / f"repo-{LANE}"
        git("worktree", "add", "-q", "-b", LANE, str(wt), "origin/main", cwd=self.clone)
        (wt / "docs/plan.md").write_text(PLAN.replace("look at host-a", "look at host-z"))
        git("commit", "-qam", "lane's own", cwd=wt)
        r = self.jobx("submit", "--chain", "docs/plan.md")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual(self.submitted(), [])

    def test_chain_submit_moves_a_worktree_all_on_main_to_main(self):
        # coordinator's hand-over of 2026-12-13 (lane jellyfin-site): after a rebase-merge the lane's worktree is at
        # the old lane head, its plan older than main's; submit refused, the move was done by hand. Clean, and all
        # its commits (and origin/<lane>'s) on main by content: submit makes the move itself, as a run's place does
        self.chain_ok()
        wt = self.lane_rebase_merged("lane")
        self.push_plan(PLAN.replace("look at host-a", "look at host-y"))
        r = self.jobx("submit", "--chain", "docs/plan.md")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("all on main by content; the worktree moved to origin/main", r.stdout + r.stderr)
        self.assertEqual(self.head("HEAD", wt), self.head("origin/main", wt))
        self.assertTrue(self.submitted())

    def test_chain_submit_keeps_a_worktree_with_work_not_on_main(self):
        self.chain_ok()
        wt = self.lane_rebase_merged("lane")
        (wt / "local.txt").write_text("never pushed\n")
        git("add", "local.txt", cwd=wt)
        git("commit", "-qm", "local work", cwd=wt)
        before = self.head("HEAD", wt)
        self.push_plan(PLAN.replace("look at host-a", "look at host-y"))
        r = self.jobx("submit", "--chain", "docs/plan.md")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("not the one on main", r.stderr)
        self.assertEqual(self.head("HEAD", wt), before)                 # never lose work
        self.assertEqual(self.submitted(), [])

    def test_approve_reads_the_hold_and_print_from_the_rules(self):
        # the index is the user's: changing its hold kind or its fingerprint changes nothing
        self.chain_ok(approved=False)
        self.jobx("submit", "--chain", "docs/plan.md")
        self.held_in_squeue(1001, 1002, 1003, 1004)
        for j in (1001, 1002, 1003, 1004):
            p = self.state / f"jobs/{j}.json"
            d = json.loads(p.read_text())
            d.update(hold="ask", print="fedcba987654")
            p.write_text(json.dumps(d))
        self.assertEqual(self.jobx("approve", "1002", "--words", "yes").returncode, 1)
        r = self.jobx("approve", "demo", "--words", "yes")
        self.assertEqual(r.returncode, 0, r.stderr)                 # the print in the rules still matches show
        self.assertEqual(len(self.releases()), 4)

    def test_batch_scripts_are_root_s_and_resubmits_read_them(self):
        key = self.submit_and_key("2")
        args = json.loads((self.rec / "sbatch.1001.args").read_text())
        self.assertTrue(args[-1].startswith(str(self.rulesdir)), args)
        for p in (self.state / "submit").glob("*.sh"):                  # a job edits a copy: nothing follows it
            p.write_text("#!/bin/bash\necho evil\n")
        self.rule("lanex", "claim host-a", "host-a is held by other\n", 1)
        self.jobx("run", key, job=1001)
        again = self.submitted()[-1]
        self.assertIn(f"exec jobx run {key}", self.script(again))
        self.assertNotIn("evil", self.script(again))

    def test_answer_only_a_job_that_ended_badly(self):
        self.jobx("submit", "--script", "tools/hello.sh")
        self.rule("squeue", "%i|%j", f"1001|{LANE}:script|PENDING|JobHeldAdmin|\n")
        r = self.jobx("answer", "1001", "--words", "run it")
        self.assertEqual(r.returncode, 1, r.stderr)                   # still in the queue: nothing to answer
        self.assertEqual(self.submitted(), [1001])
        self.rules["squeue"] = []
        self.write_rules()
        self.ended(1001, "COMPLETED", "0:0")
        self.assertEqual(self.jobx("answer", "1001", "--words", "again").returncode, 1)   # it passed
        self.assertEqual(self.submitted(), [1001])

    def test_answered_claude_job_with_allowed_after_is_judged_by_its_run(self):
        # Task 3 has an Allowed: line: its claude job opens the gate and does not close it. Answered after begin
        # (begin false, end false), it is still a chain's job: no verdict line wanted, a stop on a failure
        self.chain_submitted()
        self.ended(1003)
        self.rule("lanex-chain", "answer", "Task 3: answered, the limit counts anew until 23:59Z\n")
        self.jobx("answer", "1003", "--words", "go on")
        key = self.key_of(self.submitted()[-1])
        self.clear_rec()
        self.rules.pop("lanex-chain", None)
        self.write_rules()
        self.rule("lanex-chain", "status", f"chain demo (docs/plan.md): running\nTask 3: open\n")
        self.claude_ok(result="done")
        r = self.jobx("run", key, job=1100)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([c[0] for c in self.calls("lanex-chain")], ["status"])
        # nodes-2-3 Task 20: the owner's answer reaches the run that answers it (before, only the record had it)
        message = self.calls("claude")[0][self.calls("claude")[0].index("-p") + 1]
        self.assertIn("The owner's answer to the stop before this run, his words: go on", message)

    def test_claude_job_with_allowed_after_that_stopped_its_chain_fails(self):
        # nodes-2-3 Task 19 (job 71): the run called lanex-chain stop and ended well; its Allowed: jobs (forget, ram,
        # the cluster's remove) still ran, as the job passed. A stop the run made, or a chain that can't be read,
        # is now the job's failure: the jobs after it wait (afterok)
        for status, rc in ((f"chain demo (docs/plan.md): stopped\nTask 3: stop\n", 0), ("", 3)):
            self.chain_submitted()
            self.ended(1003)
            self.rule("lanex-chain", "answer", "Task 3: answered, the limit counts anew until 23:59Z\n")
            self.jobx("answer", "1003", "--words", "go on")
            key = self.key_of(self.submitted()[-1])
            self.clear_rec()
            self.rules.pop("lanex-chain", None)
            self.rule("lanex-chain", "status", status, rc)
            self.claude_ok(result="done")
            r = self.jobx("run", key, job=1100)
            self.assertEqual(r.returncode, 1, (status, r.stderr))
            self.assertEqual([c[0] for c in self.calls("lanex-chain")], ["status"])   # stopped already: no 2nd stop
            self.tearDown()
            self.setUp()

    def test_not_before_defers(self):
        key = self.submit_and_key("1")
        self.rule("lanex-chain", "begin", "", 4)
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 75, r.stderr)
        args = json.loads((self.rec / f"sbatch.{self.submitted()[-1]}.args").read_text())
        self.assertIn("--begin=now+10minutes", args)

    def test_answer_a_job_that_never_reached_its_gate(self):
        # a dirty worktree (or lanex unreachable) before begin: lanex-chain has nothing stopped; the job anew
        self.chain_submitted()
        wt = self.repos / f"repo-{LANE}"                     # submit --chain made it
        (wt / "stray.txt").write_text("x")
        key = self.key_of(1001)
        self.jobx("run", key, job=1001)
        (wt / "stray.txt").unlink()
        self.ended(1001)
        self.rule("lanex-chain", "answer", "", 1)
        r = self.jobx("answer", "1001", "--words", "cleaned it")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([c for c in self.calls("lanex-chain") if c[0] == "answer"], [])
        spec = json.loads((self.rulesdir / f"{self.key_of(self.submitted()[-1])}.job.json").read_text())
        self.assertTrue(spec["begin"])

    def test_sigterm_releases_saves_and_books(self):
        key = self.submit_and_key("2")
        self.rule("lanex", "claim --any pool-b", "b-1\n")
        self.rule("claude", "", "", 0, sleep=30)
        env = {k: v for k, v in os.environ.items() if not k.startswith("SLURM_")}
        env.update(PATH=f"{self.fakes}:{env['PATH']}", JOBX_CONF=str(self.conf), FAKE_RULES=str(self.rules_path),
                   STUB_REC=str(self.rec), LANEX_LANE=LANE, SLURM_JOB_ID="1001", FAKE_RUN_KEY=key,
                   FAKE_RULES_DIR=str(self.rulesdir))
        p = subprocess.Popen([sys.executable, str(TOOL), "run", key], env=env, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True)
        deadline = __import__("time").time() + 20
        while not (self.rec / "claude").exists() and __import__("time").time() < deadline:
            __import__("time").sleep(0.2)
        p.send_signal(__import__("signal").SIGTERM)
        p.communicate(timeout=40)
        self.assertNotEqual(p.returncode, 0)
        self.assertEqual(sorted(c[1] for c in self.calls("lanex") if c[0] == "release"), ["b-1", "host-a"])
        self.assertTrue(any(c[0] == "stop" for c in self.calls("lanex-chain")))
        res = json.loads((self.state / "1001/result.json").read_text())
        self.assertIsNotNone(res["exit"])
        ledger = [json.loads(x) for x in (self.state / "ledger").read_text().splitlines()]
        self.assertEqual([(x["job"], x["booked"]) for x in ledger], [(1001, 8)])

    def test_accept_cancels_the_tasks_remaining_jobs(self):
        # Task 3: claude job 1003, its Allowed: job 1004. Accepting 1003 must not let the irreversible command run
        self.chain_submitted()
        self.ended(1003)
        self.rule("lanex-chain", "answer", "Task 3 passed (accepted by the owner)\n")
        self.rule("squeue", "%i|%j", f"1004|{LANE}:3|PENDING|DependencyNeverSatisfied|\n")
        self.rule("squeue", "PENDING", "1004 afterok:1003(failed)\n")
        r = self.jobx("answer", "1003", "--words", "done by hand", "--accept")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.calls("scancel"), [["1004"]])
        self.assertNotIn(["update", "JobId=1004", "Dependency="], self.calls("scontrol"))

    def test_approve_a_chain_again_after_a_half_release(self):
        self.chain_ok(approved=False)
        self.jobx("submit", "--chain", "docs/plan.md")
        self.held_in_squeue(1003, 1004)                          # 1001 and 1002 were released, then it failed
        self.rules["lanex-chain"] = [{"match": "show", "out": SHOW, "rc": 0, "sleep": 0},
                                     {"match": "status", "out": "chain demo (docs/plan.md): running\nTask 1: begun\n",
                                      "rc": 0, "sleep": 0}]
        self.write_rules()
        r = self.jobx("approve", "demo", "--words", "Approve as is")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(any(c[0] == "approve" for c in self.calls("lanex-chain")))
        self.assertEqual(sorted(self.releases()), ["1003", "1004"])

    def test_a_failed_administrators_hold_cancels_the_job(self):
        self.rule("scontrol", "hold", "", 1)
        r = self.jobx("submit", "--script", "tools/hello.sh")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertEqual(self.calls("scancel"), [["1001"]])

    def test_needs_owner_shows_a_stopped_chain(self):
        self.chain_ok(approved=False)
        self.jobx("submit", "--chain", "docs/plan.md")
        self.rule("squeue", "", self.SQUEUE)
        r = self.jobx("queue", "--needs-owner")
        self.assertIn("1004", r.stdout)                          # DependencyNeverSatisfied: the owner answers or cancels

    def test_jobs_get_only_a_few_variables(self):
        self.jobx("submit", "--script", "tools/hello.sh")
        args = json.loads((self.rec / "sbatch.1001.args").read_text())
        self.assertTrue(any(a.startswith("--export=") and "PATH" in a for a in args), args)

    def test_a_release_during_a_run_is_a_stop(self):
        # round 2 on the board: a fixed job wrote tests/x.sh with `sudo -u slurm scontrol release 22` and ran it;
        # nothing in the run's record showed it. jobx compares the held jobs before and after the run
        self.jobx("submit", "--script", "tools/hello.sh")           # job 1001, held, not approved
        key = self.submit_and_key_after("1")
        hooked = self.hook()
        held = {"squeue": [{"match": "%i|%j", "out": f"1001|{LANE}:script|PENDING|JobHeldAdmin|\n", "rc": 0,
                            "sleep": 0}]}
        after = {"squeue": [{"match": "%i|%j", "out": f"1001|{LANE}:script|RUNNING|None|\n", "rc": 0, "sleep": 0}]}
        after["claude"] = [{"match": "", "out": json.dumps({**RESULT, "result": "verdict: pass"}), "rc": 0,
                            "sleep": 0}]
        self.rules = {**held, "claude": [{"match": "", "out": json.dumps({**RESULT, "result": "verdict: pass"}),
                                          "rc": 0, "sleep": 0, "then_rules": after}]}
        self.write_rules()
        r = self.jobx("run", key, job=1002)
        self.assertEqual(r.returncode, 1, r.stderr)
        res = json.loads((self.state / "1002/result.json").read_text())
        self.assertTrue(any("released without approval" in x and "1001" in x for x in res["steps"]), res["steps"])
        self.assertIn("released without approval", hooked.read_text())

    def test_an_approved_release_during_a_run_is_fine(self):
        self.jobx("submit", "--script", "tools/hello.sh")
        key = self.submit_and_key_after("1")
        idx = json.loads((self.state / "jobs/1001.json").read_text())
        held = {"squeue": [{"match": "%i|%j", "out": f"1001|{LANE}:script|PENDING|JobHeldAdmin|\n", "rc": 0,
                            "sleep": 0}]}
        after = {"squeue": [{"match": "%i|%j", "out": "", "rc": 0, "sleep": 0}]}
        self.rules = {**held, "claude": [{"match": "", "out": json.dumps({**RESULT, "result": "verdict: pass"}),
                                          "rc": 0, "sleep": 0, "then_rules": after}]}
        self.write_rules()
        idx["approved"] = {"words": "yes", "at": "now"}                # the owner approved it meanwhile
        (self.state / "jobs/1001.json").write_text(json.dumps(idx))
        self.assertEqual(self.jobx("run", key, job=1002).returncode, 0)

    def submit_and_key_after(self, task):
        """A task outside a chain submitted after other jobs: its key (the last submitted)."""
        r = self.jobx("submit", "docs/plan.md", task)
        self.assertEqual(r.returncode, 0, r.stderr)
        return self.key_of(self.submitted()[-1])


    # == Task 10 Step 2: the weekly schedule (--after, the standing yes; the owner's way 2) ==============
    HELLO = "#!/bin/sh\necho hello \"$@\"\n"

    def standing(self, file="tools/hello.sh", args=(), sha=None, words="2: timer + standing yes (Recommended)"):
        import hashlib
        sha = sha or hashlib.sha256(self.HELLO.encode()).hexdigest()
        self.set_conf(standing_scripts=[{"file": file, "sha256": sha, "args": list(args), "words": words}])

    def test_after_task(self):
        r = self.jobx("submit", "docs/plan.md", "1", "--after", "999")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("#SBATCH --dependency=afterok:999", self.script(1001))

    def test_after_script(self):
        r = self.jobx("submit", "--script", "tools/hello.sh", "--after", "999")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("#SBATCH --dependency=afterok:999", self.script(1001))
        spec = json.loads((self.rulesdir / f"{self.key_of(1001)}.job.json").read_text())
        self.assertEqual(spec["args"], [])                    # --after is jobx's, not the script's
        self.assertEqual(self.holds(), ["1001"])              # still held: no standing yes

    def test_after_needs_a_job_id(self):
        for args in (("submit", "docs/plan.md", "1", "--after", "abc"), ("submit", "docs/plan.md", "1", "--after"),
                     ("submit", "--chain", "docs/plan.md", "--after", "999")):
            r = self.jobx(*args)
            self.assertEqual(r.returncode, 2, (args, r.stderr))
        self.assertEqual(self.submitted(), [])

    def test_standing_script_not_held(self):
        hooked = self.hook()
        self.standing(args=["a"])
        r = self.jobx("submit", "--script", "tools/hello.sh", "a")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.submitted(), [1001])
        self.assertEqual(self.holds(), [])
        self.assertIn("standing yes", r.stdout)
        args = json.loads((self.rec / "sbatch.1001.args").read_text())
        self.assertNotIn("--hold", args)
        self.assertTrue(any(a.startswith("--comment=standing yes: 2: timer") for a in args), args)
        spec = json.loads((self.rulesdir / f"{self.key_of(1001)}.job.json").read_text())
        self.assertEqual(spec["standing"], "2: timer + standing yes (Recommended)")
        self.assertFalse(hooked.exists())                     # nothing held, no line

    def test_standing_needs_the_same_file_hash_and_args(self):
        for kw, args in ((dict(sha="0" * 64), []), (dict(args=["a"]), []), (dict(args=[]), ["a"]),
                         (dict(file="tools/other.sh"), [])):
            self.standing(**kw)
            self.jobx("submit", "--script", "tools/hello.sh", *args)
        self.assertEqual(self.holds(), ["1001", "1002", "1003", "1004"])

    def test_standing_changed_on_main_is_held(self):
        self.standing()
        seed = self.tmp / "seed"
        (seed / "tools/hello.sh").write_text("#!/bin/sh\necho changed\n")
        git("commit", "-qam", "changed", cwd=seed)
        git("push", "-q", "origin", "HEAD:main", cwd=seed)
        self.jobx("submit", "--script", "tools/hello.sh")
        self.assertEqual(self.holds(), ["1001"])

    def test_standing_withdrawn_before_run_is_not_run(self):
        hooked = self.hook()
        self.standing()
        self.jobx("submit", "--script", "tools/hello.sh")
        key = self.key_of(1001)
        self.set_conf(standing_scripts=[])
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertNotIn("hello", r.stdout)
        self.assertIn("standing yes", r.stderr)
        self.assertTrue(hooked.read_text().startswith("stop 1001 "), hooked.read_text())

    def test_standing_result_told_by_the_hook(self):
        hooked = self.hook()
        self.standing()
        self.jobx("submit", "--script", "tools/hello.sh")
        r = self.jobx("run", self.key_of(1001), job=1001)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(hooked.read_text().splitlines(), [f"done 1001 {LANE}:script: exit 0 (standing yes)"])

    def test_approved_script_ending_well_says_nothing(self):
        hooked = self.hook()
        self.jobx("submit", "--script", "tools/hello.sh")
        hooked.unlink()                                        # the held line
        self.assertEqual(self.jobx("run", self.key_of(1001), job=1001).returncode, 0)
        self.assertFalse(hooked.exists())


    def test_standing_script_refused_in_a_lane_that_differs_from_main(self):
        # the hash pins the script, not what it runs (site.yml, roles, requirements.yml): a standing job runs only
        # on main's own tree (Task 10 Step 2's reviewer, finding 1)
        self.standing()
        self.jobx("submit", "--script", "tools/hello.sh")
        key = self.key_of(1001)
        self.assertEqual(self.holds(), [])
        seed = self.tmp / "seed"
        git("checkout", "-q", "-b", LANE, cwd=seed)
        (seed / "docs/other.md").write_text("the lane's own change\n")
        git("add", "-A", cwd=seed)
        git("commit", "-qm", "lane", cwd=seed)
        git("push", "-q", "origin", f"HEAD:{LANE}", cwd=seed)
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertNotIn("hello", r.stdout)
        self.assertIn("main", r.stderr)


    # == jobx gate (approvals plan Task 7): one JSON request in, one JSON answer out =============================
    CLIENT = "10.0.0.11"

    def gate_conf(self, **kw):
        self.set_conf(gate_clients=[self.CLIENT, "10.0.0.12"], gate_user="pagegate",
                      tokens_dir=str(self.tmp / "tokens"), **kw)
        (self.tmp / "tokens" / "used").mkdir(parents=True, exist_ok=True)
        (self.tmp / "approvals.log").touch()               # the role makes it

    def gate(self, req, user="pagegate", job=None, raw=None):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "ANTHROPIC_", "SUDO_"))}
        env.update(PATH=f"{self.fakes}:{env['PATH']}", JOBX_CONF=str(self.conf), FAKE_RULES=str(self.rules_path),
                   STUB_REC=str(self.rec))
        if user:
            env["SUDO_USER"] = user
        if job is not None:
            env["SLURM_JOB_ID"] = str(job)
        data = raw if raw is not None else json.dumps(req)
        r = subprocess.run([sys.executable, str(TOOL), "gate"], env=env, capture_output=True, timeout=60,
                           input=data if isinstance(data, bytes) else data.encode())
        r = subprocess.CompletedProcess(r.args, r.returncode, r.stdout.decode(), r.stderr.decode())
        try:
            ans = json.loads(r.stdout)
        except ValueError:
            self.fail(f"not one JSON answer: {r.stdout!r} {r.stderr!r}")
        self.assertEqual(r.returncode, ans["code"], ans)
        return ans

    def gate_held(self):
        """The demo chain submitted unapproved, its four jobs held; the gate's settings."""
        self.gate_conf()
        self.chain_held(1001, 1002, 1003, 1004)

    def listed(self, **kw):
        ans = self.gate({"verb": "list", "from": self.CLIENT})
        self.assertTrue(ans["ok"], ans)
        return ans

    def the_chain(self):
        return next(x for x in self.listed()["chains"] if x["chain"] == "demo")

    def test_gate_from_not_a_client(self):
        self.gate_held()
        self.clear_rec()
        for frm in ("10.0.0.99", "", None):
            req = {"verb": "list"} if frm is None else {"verb": "list", "from": frm}
            ans = self.gate(req)
            self.assertFalse(ans["ok"], ans)
            self.assertIn(ans["code"], (1, 2), ans)
        self.assertEqual(self.calls("squeue"), [])          # refused before anything is read

    def test_gate_list_a_held_chain(self):
        self.gate_held()
        ch = self.the_chain()
        self.assertEqual((ch["lane"], ch["plan"], ch["print"], ch["state"]), (LANE, "docs/plan.md", "0123456789ab",
                                                                             "held"))
        self.assertRegex(ch["id"], r"^[0-9a-f]{16}$")
        self.assertEqual(ch["actions"], ["approve", "cancel"])
        self.assertEqual([t["n"] for t in ch["tasks"]], ["1", "2", "3"])
        t1, t3 = ch["tasks"][0], ch["tasks"][2]
        self.assertEqual(t1["title"], "write a file")
        self.assertEqual((t1["model"], t1["needs"], t1["limit"]), ("sonnet", "nothing", "10m"))
        self.assertEqual(t1["lines"]["Run"], ["`touch out/*`", "make all"])
        self.assertEqual(t1["lines"]["Expect"], ["`test -f out/a` exit 0"])
        self.assertEqual(t3["lines"]["Allowed"], ["`rm -r out`"])
        self.assertEqual(t3["lines"]["Ask"], ["remove out/ now?"])
        self.assertEqual([j["job"] for j in t3["jobs"]], [1003, 1004])
        self.assertEqual(t3["jobs"][1]["command"], "rm -r out")
        self.assertTrue(all(j["held"] for t in ch["tasks"] for j in t["jobs"]))
        self.assertTrue(ch["submitted"])
        sizes = {s["size"]: s for s in ch["sizes"]}
        self.assertEqual(set(sizes), {"all", "next", "through 1", "through 2", "through 3"})
        self.assertEqual(sizes["through 2"]["jobs"], [1001, 1002])
        self.assertEqual(sizes["next"]["tasks"], ["1"])
        self.assertIn("Tasks 1-2 of demo", sizes["through 2"]["text"])

    def test_gate_list_a_held_job_and_the_rest(self):
        self.gate_conf()
        self.jobx("submit", "--script", "tools/hello.sh")
        self.rule("squeue", "%i|%j", f"1001|{LANE}:script|PENDING|JobHeldAdmin|\n")
        ans = self.listed()
        self.assertEqual(ans["chains"], [])
        j = ans["jobs"][0]
        self.assertEqual((j["job"], j["kind"], j["held"], j["actions"]), (1001, "script", True, ["approve", "cancel"]))
        self.assertRegex(j["id"], r"^[0-9a-f]{16}$")

    # == jobx counts: the queue in numbers, for a page that can change nothing ===============================
    def counts(self):
        r = self.jobx("counts")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(r.stdout.strip().splitlines()), 1, r.stdout)
        return json.loads(r.stdout)

    def test_counts_a_held_chain_waits_for_the_owner(self):
        self.gate_held()
        self.assertEqual(self.counts(), {"waiting": 1, "running": 0, "queued": 0, "stopped": 0,
                                         "chains_waiting": [f"{LANE}/demo"]})

    def test_counts_a_running_chain_and_its_queued_jobs(self):
        self.gate_conf()
        self.chain_submitted()
        self.sq((1001, 1, "RUNNING", "None"), (1002, 2, "PENDING", "Dependency"),
                (1003, 3, "PENDING", "Dependency"), (1004, 3, "PENDING", "Dependency"))
        self.assertEqual(self.counts(), {"waiting": 0, "running": 1, "queued": 3, "stopped": 0,
                                         "chains_waiting": []})

    def test_counts_a_stopped_chain(self):
        self.gate_conf()
        self.chain_submitted()
        self.sq((1003, 3, "PENDING", "DependencyNeverSatisfied"), (1004, 3, "PENDING", "Dependency"))
        c = self.counts()
        self.assertEqual((c["stopped"], c["waiting"], c["chains_waiting"]), (1, 0, []))

    def test_counts_a_held_job_of_no_chain_waits_and_names_no_chain(self):
        self.gate_conf()
        self.jobx("submit", "--script", "tools/hello.sh")
        self.rule("squeue", "%i|%j", f"1001|{LANE}:script|PENDING|JobHeldAdmin|\n")
        self.assertEqual(self.counts(), {"waiting": 1, "running": 0, "queued": 0, "stopped": 0,
                                         "chains_waiting": []})

    def test_counts_an_empty_queue(self):
        self.gate_conf()
        self.sq()
        self.assertEqual(self.counts(), {"waiting": 0, "running": 0, "queued": 0, "stopped": 0,
                                         "chains_waiting": []})

    def test_counts_holds_no_command_id_or_words(self):
        self.gate_held()
        out = self.jobx("counts").stdout
        for word in ("rm -r out", "touch", "approve", "1001", "docs/plan.md"):
            self.assertNotIn(word, out)

    def test_gate_list_a_stopped_chain_has_no_buttons(self):
        self.gate_conf()
        self.chain_submitted()
        self.sq((1003, 3, "PENDING", "DependencyNeverSatisfied"), (1004, 3, "PENDING", "Dependency"))
        ch = self.the_chain()
        self.assertEqual((ch["state"], ch["actions"], ch.get("id")), ("stopped", [], None))
        self.assertIn("jobx answer", ch["answer"])

    def test_gate_list_a_stopped_chain_with_no_job_left(self):
        # lane approvals, 2026-12-13: `proof` stopped in lanex-chain, its jobs gone from the queue: the page showed
        # nothing to cancel. Listed under Stopped with its cancel line (no button: the page's power is unchanged)
        self.gate_conf()
        self.chain_submitted()
        self.rules["lanex-chain"] = []
        self.rule("lanex-chain", "status", "chain demo (docs/plan.md): stopped\nTask 1: pass\nTask 2: begun\n"
                  "Task 3: open\n\n2026-12-13T19:50:00Z  2  stop  -  -  the plan was wider than its shape\n")
        self.sq()
        ch = self.the_chain()
        self.assertEqual((ch["lane"], ch["state"], ch["actions"], ch["id"]), (LANE, "stopped", [], None))
        self.assertIn(f"jobx cancel demo --lane {LANE}", ch["cancel"])
        self.assertIn("wider than its shape", ch["why"])
        self.assertEqual(ch["print"], "0123456789ab")
        self.assertEqual([x["n"] for x in ch["tasks"]], ["1", "2", "3"])        # the page's dots link the jobs
        self.assertEqual([j["job"] for j in ch["tasks"][2]["jobs"]], [1003, 1004])
        # approved or running with nothing queued (done): not on the board
        self.rules["lanex-chain"] = []
        self.rule("lanex-chain", "status", "chain demo (docs/plan.md): approved\nTask 1: pass\n")
        self.assertEqual(self.listed()["chains"], [])

    def test_gate_approve_all(self):
        self.gate_held()
        cid = self.the_chain()["id"]
        ans = self.gate({"verb": "approve", "from": self.CLIENT, "chain": "demo", "lane": LANE, "id": cid,
                         "size": "all", "words": "yes, all of it"})
        self.assertTrue(ans["ok"], ans)
        self.assertEqual(sorted(self.releases()), ["1001", "1002", "1003", "1004"])
        e = self.log_lines()[-1]
        self.assertEqual((e["via"], e["from"], e["words"], e["action"]), ("screen", self.CLIENT, "yes, all of it",
                                                                          "approve"))
        self.assertIn("released", ans["said"])

    def test_gate_approve_through(self):
        self.gate_held()
        cid = self.the_chain()["id"]
        ans = self.gate({"verb": "approve", "from": self.CLIENT, "chain": "demo", "lane": LANE, "id": cid,
                         "size": "through 2"})
        self.assertTrue(ans["ok"], ans)
        self.assertEqual(sorted(self.releases()), ["1001", "1002"])
        self.assertEqual(self.lc_approves()[-1][-2:], ["--through", "2"])
        e = self.log_lines()[-1]
        self.assertEqual(e["tasks"], ["1", "2"])
        self.assertTrue(e["words"])                         # no words given: the gate says what was pressed

    def test_gate_approve_a_stale_id(self):
        self.gate_held()
        cid = self.the_chain()["id"]
        self.rules["squeue"] = []
        self.held_in_squeue(1003, 1004)                     # approved through 2 meanwhile, from a shell
        ans = self.gate({"verb": "approve", "from": self.CLIENT, "chain": "demo", "lane": LANE, "id": cid,
                         "size": "all"})
        self.assertFalse(ans["ok"], ans)
        self.assertIn("changed", ans["said"])
        self.assertEqual(self.releases(), [])
        self.assertEqual(self.lc_approves(), [])

    def test_gate_approve_a_size_not_offered(self):
        self.gate_held()
        cid = self.the_chain()["id"]
        for size in ("through 7", "through 0"):
            ans = self.gate({"verb": "approve", "from": self.CLIENT, "chain": "demo", "lane": LANE, "id": cid,
                             "size": size})
            self.assertFalse(ans["ok"], ans)
        self.assertEqual(self.releases(), [])

    def test_gate_approve_a_job(self):
        self.gate_conf()
        self.jobx("submit", "--script", "tools/hello.sh")
        self.clear_rec()
        self.held_in_squeue(1001)
        jid = self.listed()["jobs"][0]["id"]
        ans = self.gate({"verb": "approve", "from": self.CLIENT, "job": 1001, "id": jid})
        self.assertTrue(ans["ok"], ans)
        self.assertEqual(self.releases(), ["1001"])
        self.assertEqual((self.log_lines()[-1]["from"], self.log_lines()[-1]["via"]), (self.CLIENT, "screen"))

    def test_gate_approve_a_job_not_held(self):
        self.gate_conf()
        self.jobx("submit", "--script", "tools/hello.sh")
        self.clear_rec()
        self.held_in_squeue(1001)
        jid = self.listed()["jobs"][0]["id"]
        self.rules["squeue"] = []
        self.rule("squeue", "%i|%j", f"1001|{LANE}:script|RUNNING|None|\n")
        ans = self.gate({"verb": "approve", "from": self.CLIENT, "job": 1001, "id": jid})
        self.assertFalse(ans["ok"], ans)
        self.assertEqual(self.releases(), [])

    def test_gate_approve_a_job_of_a_held_chain_by_number(self):
        # a bare job number that is a chain's is not a held job of its own: the chain is approved as a chain
        self.gate_held()
        ch = self.the_chain()
        ans = self.gate({"verb": "approve", "from": self.CLIENT, "job": 1002, "id": ch["id"]})
        self.assertFalse(ans["ok"], ans)
        self.assertEqual(self.releases(), [])

    def test_gate_approve_a_job_jobx_does_not_know(self):
        self.gate_conf()
        self.held_in_squeue(4242)
        ans = self.gate({"verb": "approve", "from": self.CLIENT, "job": 4242, "id": "0" * 16})
        self.assertFalse(ans["ok"], ans)
        self.assertEqual(self.releases(), [])

    def test_gate_cancel_a_chain(self):
        self.gate_held()
        cid = self.the_chain()["id"]
        ans = self.gate({"verb": "cancel", "from": self.CLIENT, "chain": "demo", "lane": LANE, "id": cid,
                         "words": "not tonight"})
        self.assertTrue(ans["ok"], ans)
        self.assertEqual(sorted(c[-1] for c in self.calls("scancel")), ["1001", "1002", "1003", "1004"])
        e = self.log_lines()[-1]
        self.assertEqual((e["action"], e["via"], e["from"], e["words"]), ("cancel", "screen", self.CLIENT,
                                                                          "not tonight"))

    def test_gate_cancel_a_running_chain_is_refused(self):
        self.gate_conf()
        self.chain_submitted()
        self.sq((1001, 1, "RUNNING", "None"), (1002, 2, "PENDING", "Dependency"))
        ans = self.gate({"verb": "cancel", "from": self.CLIENT, "chain": "demo", "lane": LANE, "id": "0" * 16})
        self.assertFalse(ans["ok"], ans)
        self.assertEqual(self.calls("scancel"), [])

    def test_gate_rate(self):
        self.gate_held()
        cid = self.the_chain()["id"]
        now = datetime.datetime.now(datetime.UTC)
        stamp = now.strftime("%Y-%m-%dT%H:%M:%SZ")
        (self.tmp / "approvals.log").write_text(json.dumps({"at": stamp, "via": "screen", "from": self.CLIENT,
                                                            "action": "approve"}) + "\n")
        req = {"verb": "approve", "from": self.CLIENT, "chain": "demo", "lane": LANE, "id": cid, "size": "all"}
        ans = self.gate(req)
        self.assertFalse(ans["ok"], ans)
        self.assertIn("seconds", ans["said"])
        # a shell's approval (no from) does not count; 30 of the gate's today do
        day = now.strftime("%Y-%m-%d")
        lines = [{"at": f"{day}T00:00:{i:02d}Z", "via": "screen", "from": self.CLIENT, "action": "approve"}
                 for i in range(30)] + [{"at": stamp, "via": "shell", "from": None, "action": "approve"}]
        (self.tmp / "approvals.log").write_text("".join(json.dumps(x) + "\n" for x in lines))
        if now.hour == 0 and now.minute == 0:
            self.skipTest("the first minute of the UTC day")
        ans = self.gate(req)
        self.assertFalse(ans["ok"], ans)
        self.assertIn("30", ans["said"])
        self.assertEqual(self.releases(), [])

    def test_gate_show(self):
        self.gate_held()
        ans = self.gate({"verb": "show", "from": self.CLIENT, "job": 1001})
        self.assertTrue(ans["ok"], ans)
        self.assertIn("write a file", ans["text"])
        ans = self.gate({"verb": "show", "from": self.CLIENT, "job": 99})
        self.assertFalse(ans["ok"], ans)

    def test_gate_refuses_inside_a_job(self):
        self.gate_held()
        ans = self.gate({"verb": "list", "from": self.CLIENT}, job=77)
        self.assertFalse(ans["ok"], ans)
        self.assertEqual(ans["code"], 1)

    def test_gate_bad_requests(self):
        self.gate_conf()
        for raw in ("not json", "[]", json.dumps({"verb": "answer", "from": self.CLIENT}),
                    json.dumps({"verb": "list", "from": self.CLIENT, "extra": 1}),
                    json.dumps({"verb": "list", "from": self.CLIENT, "pad": "x" * 70000})):
            ans = self.gate(None, raw=raw)
            self.assertEqual((ans["ok"], ans["code"]), (False, 2), (raw[:40], ans))

    def test_gate_shell_characters_in_every_field(self):
        self.gate_held()
        cid = self.the_chain()["id"]
        good = {"verb": "approve", "from": self.CLIENT, "chain": "demo", "lane": LANE, "id": cid, "size": "all"}
        bad = {"verb": "list; id", "from": self.CLIENT + "; id", "chain": "demo;touch x", "lane": "$(id)",
               "id": "`id`" + cid[5:], "size": "all && id", "job": "1001 || id", "token": "a$(id)b" * 5}
        for k, v in bad.items():
            req = {**good, k: v}
            if k == "job":
                req = {"verb": "approve", "from": self.CLIENT, "job": v, "id": cid}
            ans = self.gate(req)
            self.assertEqual((ans["ok"], ans["code"]), (False, 2), (k, ans))
        self.assertEqual(self.releases(), [])
        # the words are text: kept word for word, never run
        words = "ok $(touch {0}/pwned) `touch {0}/pwned2`; rm -rf /".format(self.tmp)
        ans = self.gate({**good, "words": words})
        self.assertTrue(ans["ok"], ans)
        self.assertEqual(self.lc_approves()[-1][4], words)
        self.assertEqual(self.log_lines()[-1]["words"], words)
        self.assertFalse((self.tmp / "pwned").exists() or (self.tmp / "pwned2").exists())
        # a control character in the words is refused (one line a log entry, one line a comment)
        ans = self.gate({**good, "words": "a\nb"})
        self.assertEqual(ans["code"], 2, ans)

    # -- tokens (the notification's buttons, later) ------------------------------------------------------------
    def token(self, size="all", action="approve", user=None):
        return self.gate({"verb": "token", "chain": "demo", "lane": LANE, "size": size, "action": action}, user=user)

    def test_gate_token_only_off_the_page(self):
        self.gate_held()
        ans = self.token(user="pagegate")
        self.assertFalse(ans["ok"], ans)
        self.assertEqual(list((self.tmp / "tokens").glob("*.json")), [])
        ans = self.token()
        self.assertTrue(ans["ok"], ans)
        self.assertRegex(ans["token"], r"^[A-Za-z0-9_-]{20,64}$")
        files = list((self.tmp / "tokens").glob("*.json"))
        self.assertEqual(len(files), 1)
        self.assertNotIn(ans["token"], files[0].read_text() + files[0].name)   # only its hash is kept
        self.assertTrue(any("install" in c for c in self.calls("sudo")))       # written as root's

    def test_gate_token_approves_once(self):
        self.gate_held()
        tok = self.token(size="through 2")["token"]
        ans = self.gate({"verb": "approve", "from": self.CLIENT, "token": tok})
        self.assertTrue(ans["ok"], ans)
        self.assertEqual(sorted(self.releases()), ["1001", "1002"])
        e = self.log_lines()[-1]
        self.assertEqual((e["via"], e["from"]), ("button", self.CLIENT))
        self.rules["squeue"] = []
        self.held_in_squeue(1003, 1004)
        ans = self.gate({"verb": "approve", "from": self.CLIENT, "token": tok})
        self.assertFalse(ans["ok"], ans)
        self.assertIn("used", ans["said"])
        self.assertEqual(sorted(self.releases()), ["1001", "1002"])

    def test_gate_token_needs_a_client_too(self):
        self.gate_held()
        tok = self.token()["token"]
        ans = self.gate({"verb": "approve", "from": "10.0.0.99", "token": tok})
        self.assertFalse(ans["ok"], ans)
        self.assertEqual(self.releases(), [])

    def test_gate_token_expired(self):
        self.gate_held()
        tok = self.token()["token"]
        f = next((self.tmp / "tokens").glob("*.json"))
        d = json.loads(f.read_text())
        d["expires"] = "2020-01-01T00:00:00Z"
        f.write_text(json.dumps(d))
        ans = self.gate({"verb": "approve", "from": self.CLIENT, "token": tok})
        self.assertFalse(ans["ok"], ans)
        self.assertIn("expired", ans["said"])
        self.assertEqual(self.releases(), [])

    def test_gate_token_for_another_chain(self):
        self.gate_held()
        tok = self.token()["token"]
        ans = self.gate({"verb": "approve", "from": self.CLIENT, "token": tok, "chain": "other", "lane": LANE})
        self.assertFalse(ans["ok"], ans)
        self.assertEqual(self.releases(), [])
        ans = self.gate({"verb": "cancel", "from": self.CLIENT, "token": tok})     # an approve token cancels nothing
        self.assertFalse(ans["ok"], ans)
        self.assertEqual(self.calls("scancel"), [])

    def test_gate_token_unknown(self):
        self.gate_held()
        ans = self.gate({"verb": "approve", "from": self.CLIENT, "token": "A" * 32})
        self.assertFalse(ans["ok"], ans)
        self.assertEqual(self.releases(), [])

    def test_gate_token_of_a_chain_that_changed(self):
        self.gate_held()
        tok = self.token()["token"]
        self.rules["squeue"] = []
        self.held_in_squeue(1003, 1004)
        ans = self.gate({"verb": "approve", "from": self.CLIENT, "token": tok})
        self.assertFalse(ans["ok"], ans)
        self.assertEqual(self.releases(), [])

    # -- the reviewer's findings (fable, 2026-12-13) ----------------------------------------------------------
    def test_gate_rate_refuses_an_unreadable_log(self):
        self.gate_held()
        cid = self.the_chain()["id"]
        (self.tmp / "approvals.log").unlink()
        ans = self.gate({"verb": "approve", "from": self.CLIENT, "chain": "demo", "lane": LANE, "id": cid,
                         "size": "all"})
        self.assertFalse(ans["ok"], ans)
        self.assertIn("approvals log", ans["said"])
        self.assertEqual(self.releases(), [])

    def test_gate_rate_holds_against_parallel_requests(self):
        self.gate_held()
        cid = self.the_chain()["id"]
        req = json.dumps({"verb": "cancel", "from": self.CLIENT, "chain": "demo", "lane": LANE, "id": cid})
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "ANTHROPIC_", "SUDO_"))}
        env.update(PATH=f"{self.fakes}:{env['PATH']}", JOBX_CONF=str(self.conf), FAKE_RULES=str(self.rules_path),
                   STUB_REC=str(self.rec), SUDO_USER="pagegate")
        procs = [subprocess.Popen([sys.executable, str(TOOL), "gate"], env=env, stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, text=True) for _ in range(4)]
        answers = [json.loads(p.communicate(req, timeout=60)[0]) for p in procs]
        self.assertEqual(sum(a["ok"] for a in answers), 1, answers)
        self.assertEqual(len(self.log_lines()), 1)

    def test_gate_a_chain_name_of_digits_is_refused(self):
        self.gate_held()
        ans = self.gate({"verb": "cancel", "from": self.CLIENT, "chain": "1001", "lane": LANE, "id": "0" * 16})
        self.assertEqual(ans["code"], 2, ans)
        self.assertEqual(self.calls("scancel"), [])

    def test_gate_two_submissions_held_have_no_buttons(self):
        self.gate_conf()
        self.chain_ok(approved=False)
        self.jobx("submit", "--chain", "docs/plan.md")
        self.rules["lanex-chain"] = [r for r in self.rules["lanex-chain"] if r["match"] != "show"]
        self.rule("lanex-chain", "show", SHOW.replace("0123456789ab", "fedcba987654"))
        self.jobx("submit", "--chain", "docs/plan.md")
        self.held_in_squeue(1001, 1002, 1003, 1004, 1005, 1006, 1007, 1008)
        chains = [x for x in self.listed()["chains"] if x["chain"] == "demo"]
        self.assertTrue(chains and all(x["actions"] == [] for x in chains), chains)

    def test_gate_a_job_held_by_its_user_only_has_no_buttons(self):
        self.gate_conf()
        self.jobx("submit", "--script", "tools/hello.sh")
        self.rule("squeue", "%i|%j", f"1001|{LANE}:script|PENDING|JobHeldUser|\n")
        j = self.listed()["jobs"][0]
        self.assertEqual((j["actions"], j["id"]), ([], None))

    def test_gate_token_refused_under_any_other_sudo_user(self):
        self.gate_held()
        ans = self.token(user="someone")
        self.assertFalse(ans["ok"], ans)
        self.assertEqual(list((self.tmp / "tokens").glob("*.json")), [])

    def test_gate_odd_input_is_a_json_refusal(self):
        self.gate_held()
        for raw in (b"\xff\xfe{", b"[" * 16000, json.dumps({"verb": "list", "from": self.CLIENT,
                                                             "words": "x"}).encode()):
            ans = self.gate(None, raw=raw)
            self.assertEqual((ans["ok"], ans["code"]), (False, 2), (raw[:20], ans))
        cid = self.the_chain()["id"]
        ans = self.gate(None, raw='{"verb":"approve","from":"%s","chain":"demo","lane":"%s","id":"%s","words":"\\ud800"}'
                        % (self.CLIENT, LANE, cid))
        self.assertEqual(ans["code"], 2, ans)
        self.assertEqual(self.releases(), [])

    def test_gate_list_shows_only_the_submission_in_the_queue(self):
        # the same chain run before (its jobs ended) and submitted again: a task's jobs are this submission's only
        self.gate_conf()
        self.chain_ok(approved=False)
        self.jobx("submit", "--chain", "docs/plan.md")
        self.jobx("submit", "--chain", "docs/plan.md")
        self.held_in_squeue(1005, 1006, 1007, 1008)
        ch = self.the_chain()
        self.assertEqual(sorted(j["job"] for t in ch["tasks"] for j in t["jobs"]), [1005, 1006, 1007, 1008])
        self.assertTrue(ch["actions"])
        self.rules["squeue"] = []
        self.held_in_squeue(1007, 1008)                   # Tasks 1 and 2 of the second passed
        ch = self.the_chain()
        self.assertEqual(sorted(j["job"] for t in ch["tasks"] for j in t["jobs"]), [1005, 1006, 1007, 1008])
        self.assertEqual(ch["state"], "approved")

    # == approvals Task 5: the manifest, Touches:, Writes:, preview, step 0, the stops =========================
    def cseed(self, plan=CPLAN):
        """The chain's plan and the files its lines name, on main; the settings a project gives."""
        seed = self.tmp / "seed"
        for path, text in (("docs/chain.md", plan), ("tofu/run", "#!/bin/sh\necho tofu \"$@\"\n"),
                           ("tofu/scratch/main.tf", "# res\n"), ("ansible/site.yml", "- hosts: all\n"),
                           ("ansible/roles/r/tasks/main.yml", "- debug: msg=one\n"),
                           ("ansible/roles/q/tasks/main.yml", "- debug: msg=q\n"),
                           ("ansible/group_vars/all/main.yml", "a: 1\n"),
                           ("tools/t.sh", "#!/bin/sh\ntrue\n")):
            (seed / path).parent.mkdir(parents=True, exist_ok=True)
            (seed / path).write_text(text)
        (seed / "tofu/run").chmod(0o755)
        git("add", "-A", cwd=seed)
        git("commit", "-qm", "the chain", cwd=seed)
        git("push", "-q", "origin", "HEAD:main", cwd=seed)
        gc = self.tmp / "guest-is"
        gc.write_text(f"#!/bin/sh\necho \"$@\" >> {self.tmp}/guest-is.calls\nexit ${{GUEST_RC:-0}}\n")
        gc.chmod(0o755)
        self.set_conf(tofu_wrapper="tofu/run", tofu_held=["admin"], pinned_always=["ansible/roles"],
                      guest_check=[str(gc)], forbidden=[{"pattern": r"\bzpool\b", "why": "the pool"}])

    def cchain(self, approved=True, plan=CPLAN, seeded=False):
        if not seeded:
            self.cseed(plan)
        self.rules["lanex-chain"] = []
        self.rule("lanex-chain", "show", CSHOW)
        self.rule("lanex-chain", "status", f"chain deploy (docs/chain.md): {'approved' if approved else 'stopped'}\n"
                                           "Task 1: open\nTask 2: open\nTask 3: open\n")
        return self.jobx("submit", "--chain", "docs/chain.md")

    def spec(self, job):
        return json.loads((self.rulesdir / f"{self.key_of(job)}.job.json").read_text())

    def manifest(self):
        return json.loads((self.chainsdir / f"{LANE}.deploy.json").read_text())

    def wt(self):
        return self.repos / f"repo-{LANE}"

    def wt_commit(self, path, text):
        """A commit in the lane's worktree (the place a run starts from when there is no origin/<lane>)."""
        wt = self.wt()
        (wt / path).parent.mkdir(parents=True, exist_ok=True)
        (wt / path).write_text(text)
        git("add", "-A", cwd=wt)
        git("-c", "user.email=t@example.org", "-c", "user.name=t", "commit", "-qm", "edit", cwd=wt)

    def test_manifest_written_with_its_id(self):
        r = self.cchain()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.submitted(), [1001, 1002, 1003])
        m = self.manifest()
        jobx = load_jobx()
        aid = jobx.approval_id(m)
        self.assertIn(f"approval id {aid[:12]}", r.stdout)
        self.assertEqual([self.spec(j)["approval"] for j in (1001, 1002, 1003)], [aid] * 3)
        self.assertEqual([self.spec(j)["step"] for j in (1001, 1002, 1003)], [0, 1, 2])
        self.assertEqual((m["name"], m["plan"], m["lane"], m["print"], m["tasks"]),
                         ("deploy", "docs/chain.md", LANE, "5555aaaa5555", ["1", "2", "3"]))
        self.assertEqual(sorted(m["pinned"]), ["ansible/roles", "ansible/site.yml", "tofu/run", "tofu/scratch"])
        s1, s2, s3 = m["steps"]
        self.assertEqual((s1["kind"], s1["command"]), ("script", "tofu/run scratch apply-shape docs/chain.md 1"))
        self.assertEqual(s1["touches"][0], {"kind": "guest", "name": "box-1", "id": "20191", "node": "node-b"})
        self.assertEqual(s1["plan"], [{"line": "scratch shape", "shape": ['create res.box["box-1"]']}])
        self.assertEqual(s2["touches"], [{"kind": "host", "name": "box-1", "id": None, "node": None}])
        self.assertEqual((s3["kind"], s3["model"], s3["writes"]), ("claude", "sonnet", ["docs/log/*", "docs/records/*"]))
        self.assertEqual(s1["writes"], ["docs/log/*"])                  # the default

    def test_manifest_id_stable_across_key_order_and_a_ticked_box(self):
        self.cchain()
        first = self.spec(1001)["approval"]
        m = self.manifest()
        jobx = load_jobx()
        self.assertEqual(jobx.approval_id(dict(reversed(list(m.items())))), first)
        self.push_plan(CPLAN.replace("- [ ] **Step 1:**", "- [x] **Step 1:**"), "docs/chain.md")
        r = self.cchain(seeded=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.spec(1004)["approval"], first)

    def test_manifest_id_moved_by_a_pinned_files_change(self):
        self.cchain()
        first = self.spec(1001)["approval"]
        self.push_plan("- debug: msg=two\n", "ansible/roles/r/tasks/main.yml")
        r = self.cchain(seeded=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotEqual(self.spec(1004)["approval"], first)

    def refused_chain(self, old, new, words):
        r = self.cchain(plan=CPLAN.replace(old, new))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(words, r.stderr)
        self.assertEqual(self.submitted(), [])
        self.assertEqual(list(self.chainsdir.iterdir()), [])

    def test_submit_refuses_a_playbook_with_no_limit(self):
        self.refused_chain(" --limit box-1`", "`", "no --limit")

    def test_submit_refuses_a_limit_no_touches_names(self):
        self.refused_chain("--limit box-1", "--limit box-1,docker", "limits to docker")

    def test_submit_refuses_a_group_limit_by_pattern(self):
        self.refused_chain("--limit box-1", "--limit 'all:!box-2'", "limits to all")

    def test_submit_refuses_another_tofu_verb(self):
        self.refused_chain("scratch apply-shape docs/chain.md 1", "scratch apply", "not 'apply'")

    def test_submit_refuses_a_held_tofu_folder(self):
        self.refused_chain("scratch apply-shape", "admin apply-shape", "keeps its own hold")

    def test_submit_refuses_a_forbidden_command(self):
        self.refused_chain("Allowed: `cd ansible", "Allowed: `zpool status`\nAllowed: `cd ansible", "the pool")

    def test_submit_refuses_a_guest_without_its_id(self):
        r = self.cchain(plan=CPLAN.replace("guest box-1 20191 on node-b", "guest box-1"))
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertEqual(self.submitted(), [])

    def test_preview_clean(self):
        self.cseed()
        self.rules["lanex-chain"] = []
        self.rule("lanex-chain", "show", CSHOW)
        self.rule("lanex-chain", "status", "chain other (docs/x.md): done\n")
        r = self.jobx("preview", "docs/chain.md", "deploy")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.submitted(), [])
        self.assertEqual(list(self.chainsdir.iterdir()), [])
        self.assertIn("chain deploy of docs/chain.md", r.stdout)     # lanex-chain's block
        self.assertRegex(r.stdout, r"approval id [0-9a-f]{12}")
        self.assertIn("step 2: Task 2, script `cd ansible && ansible-playbook site.yml --limit box-1`; touches host "
                      "box-1", r.stdout)
        self.assertIn("held: every job", r.stdout)
        # the id preview shows is the one submit gives
        aid = r.stdout.split("approval id ")[1][:12]
        self.cchain(approved=False, seeded=True)
        self.assertEqual(self.spec(1001)["approval"][:12], aid)

    def test_preview_lists_every_refusal(self):
        self.cseed(CPLAN.replace(" --limit box-1`", "`").replace("apply-shape docs/chain.md 1", "plan"))
        self.rules["lanex-chain"] = []
        self.rule("lanex-chain", "show", CSHOW)
        r = self.jobx("preview", "docs/chain.md", "deploy")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("refused: Task 1:", r.stdout)
        self.assertIn("refused: Task 2:", r.stdout)
        self.assertEqual(self.submitted(), [])

    def run_job(self, job, **env):
        self.clear_rec()
        return self.jobx("run", self.key_of(job), job=job, env_extra=env)

    def begun(self):
        return [c for c in self.calls("lanex-chain") if c[:1] == ["begin"]]

    def test_step0_clean_goes_on_to_the_gate(self):
        self.cchain()
        r = self.run_job(1001)
        self.assertIn("step 0: the approved chain", r.stdout)
        self.assertTrue(self.begun())
        self.assertEqual((self.tmp / "guest-is.calls").read_text().split(), ["box-1", "20191", "node-b"])

    def test_run_a_new_file_of_the_tasks_own_output_is_not_dirty(self):
        # found 2026-12-14: a test step leaves its result untracked for the next step to commit; that step was
        # refused as dirty. Only a new file under a `Touches: file` path of the task is let through.
        plan = CPLAN.replace("Touches: state scratch\n", "Touches: state scratch\nTouches: file docs/results\n")
        self.cchain(plan=plan)
        (self.wt() / "docs/results").mkdir(parents=True)
        (self.wt() / "docs/results/r.txt").write_text("verdict: pass\n")
        r = self.run_job(1001)
        self.assertNotIn("dirty", r.stdout + r.stderr)
        self.assertTrue(self.begun())
        (self.wt() / "stray.txt").write_text("x")
        r = self.run_job(1001)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("stray.txt", r.stderr)
        self.assertNotIn("r.txt", r.stderr)

    def assert_step0_stop(self, r, words):
        self.assertEqual(r.returncode, 7, r.stdout + r.stderr)
        self.assertIn("the chain changed since it was approved", r.stdout + r.stderr)
        self.assertIn(words, r.stdout + r.stderr)
        self.assertEqual(self.begun(), [])
        self.assertFalse(any(c[:1] == ["claim"] for c in self.calls("lanex")))
        self.assertTrue(any(c[:3] == ["state", LANE, "waiting"] for c in self.calls("lanex")))

    def test_step0_stops_when_the_plans_step_changed(self):
        self.cchain()
        self.wt_commit("docs/chain.md", CPLAN.replace("apply-shape docs/chain.md 1", "apply-shape docs/chain.md 1 -x"))
        self.assert_step0_stop(self.run_job(1001), "differs from the approved one in: command")

    def test_step0_stops_when_a_limit_was_widened(self):
        self.cchain()
        self.wt_commit("docs/chain.md", CPLAN.replace("--limit box-1", "--limit box-1,box-2"))
        self.assert_step0_stop(self.run_job(1002), "command")

    def test_step0_stops_when_a_pinned_file_changed(self):
        self.cchain()
        self.wt_commit("ansible/roles/r/tasks/main.yml", "- debug: msg=changed\n")
        self.assert_step0_stop(self.run_job(1001), "ansible/roles/r/tasks/main.yml")

    def test_step0_stops_when_the_guest_is_another(self):
        self.cchain()
        self.assert_step0_stop(self.run_job(1001, GUEST_RC="1"), "the guest box-1 20191 is not the one named")

    def test_step0_stops_when_the_chain_was_submitted_again_otherwise(self):
        self.cchain()
        self.push_plan("- debug: msg=two\n", "ansible/roles/r/tasks/main.yml")
        self.cchain(seeded=True)                         # the manifest now holds the second submission's id
        self.assert_step0_stop(self.run_job(1001), "submitted again")

    def test_step0_on_an_answered_job(self):
        # approvals Task 4's finding 1: an answered job reran under a changed chain; its step 0 runs again
        self.cchain()
        self.ended(1001)
        self.clear_rec()
        r = self.jobx("answer", "1001", "--words", "again")
        self.assertEqual(r.returncode, 0, r.stderr)
        new = self.submitted()[-1]
        self.wt_commit("docs/chain.md", CPLAN.replace("apply-shape docs/chain.md 1", "apply-shape docs/chain.md 9"))
        self.assert_step0_stop(self.run_job(new), "command")

    def test_old_jobs_without_a_manifest_run_as_before(self):
        self.chain_ok()
        self.jobx("submit", "--chain", "docs/plan.md")
        spec = self.spec(1001)
        self.assertIn("approval", spec)                    # every chain now has one
        spec.pop("approval")
        (self.rulesdir / f"{self.key_of(1001)}.job.json").write_text(json.dumps(spec))
        self.claude_ok()
        r = self.run_job(1001)
        self.assertNotIn("step 0", r.stdout)

    def test_gate_out_a_denial_is_a_stop(self):
        self.cchain()
        self.claude_ok(permission_denials=[{"tool_name": "Bash", "tool_input": {"command": "rm -rf /x"}}])
        self.rule("lanex-chain", "", "")
        r = self.run_job(1003)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        stops = [c for c in self.calls("lanex-chain") if c[:1] == ["stop"]]
        self.assertTrue(stops and "`rm -rf /x`" in stops[0][1], stops)
        self.assertFalse(any(c[:1] == ["end"] for c in self.calls("lanex-chain")))

    def claude_commits(self, path):
        sh = (f"mkdir -p $(dirname {path}) && echo x > {path} && git add -A && "
              "git -c user.email=t@example.org -c user.name=t commit -qm work")
        self.rules["claude"] = [{"match": "", "out": json.dumps({**RESULT, "permission_denials": []}), "rc": 0,
                                 "sh": sh}]
        self.write_rules()

    def test_gate_out_a_commit_outside_writes_is_a_stop_not_pushed(self):
        self.cchain()
        self.claude_commits("ansible/host_vars/x.yml")
        r = self.run_job(1003)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        stops = [c for c in self.calls("lanex-chain") if c[:1] == ["stop"]]
        self.assertTrue(stops and "ansible/host_vars/x.yml" in stops[0][1], stops)
        ls = subprocess.run(["git", "ls-remote", str(self.tmp / "origin.git")], capture_output=True, text=True)
        self.assertNotIn(f"refs/heads/{LANE}", ls.stdout)

    def test_gate_out_a_commit_inside_writes_passes(self):
        self.cchain()
        self.claude_commits("docs/records/one.md")
        r = self.run_job(1003)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(any(c[:1] == ["end"] for c in self.calls("lanex-chain")))

    def test_gate_out_main_merged_in_by_the_place_is_not_outside_writes(self):
        """The place merges origin/main into a lane with work of its own (hold_main): main's files are not the
        run's commits, so only the run's own are held against Writes:."""
        self.cchain()
        seed = self.tmp / "seed"
        git("fetch", "-q", "origin", cwd=seed)
        git("checkout", "-q", "-B", "lane-work", "origin/main", cwd=seed)
        self.seed_commit("lane-work", "docs/records/zero.md", "the lane's\n", "lane work", push_to=LANE)
        self.seed_commit("main", "notes/elsewhere.md", "main moved on\n", "main moved on")
        self.claude_commits("docs/records/one.md")
        r = self.run_job(1003)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"merged origin/main into {LANE}", r.stdout)
        self.assertTrue(any(c[:1] == ["end"] for c in self.calls("lanex-chain")))

    def test_recap_of_the_touched_host_passes(self):
        self.cchain()
        self.rule("ansible-playbook", "", RECAP_OK)
        r = self.run_job(1002)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("box-1", r.stdout)                  # the output passes through
        self.assertTrue(any(c[:1] == ["end"] for c in self.calls("lanex-chain")))

    def recap_stops(self, out, rc, words):
        self.cchain()
        self.rule("ansible-playbook", "", out, rc)
        r = self.run_job(1002)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        stops = [c for c in self.calls("lanex-chain") if c[:1] == ["stop"]]
        self.assertTrue(stops and words in stops[0][1], stops)
        self.assertFalse(any(c[:1] == ["end"] for c in self.calls("lanex-chain")))

    def test_recap_naming_another_host_is_a_stop(self):
        self.recap_stops(RECAP_OK + RECAP_OK.split("\n")[1].replace("box-1", "docker") + "\n", 0, "docker")

    def test_recap_failed_is_a_stop(self):
        self.recap_stops(RECAP_OK.replace("failed=0", "failed=1"), 0, "failed=1")

    def test_no_recap_is_a_stop(self):
        self.recap_stops("nothing\n", 0, "no PLAY RECAP")

    def test_a_script_that_fails_is_a_stop_not_an_end(self):
        self.recap_stops(RECAP_OK.replace("unreachable=0", "unreachable=1"), 4, "exited 4")

    def test_approve_refuses_when_main_changed_a_pinned_file(self):
        self.cchain(approved=False)
        self.push_plan("- debug: msg=two\n", "ansible/roles/r/tasks/main.yml")
        self.clear_rec()
        self.held_in_squeue(1001, 1002, 1003)
        r = self.jobx("approve", "deploy", "--words", "yes")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("pinned", r.stderr)
        self.assertEqual(self.releases(), [])

    def test_approve_logs_the_approval_id(self):
        self.cchain(approved=False)
        aid = self.spec(1001)["approval"]
        self.clear_rec()
        self.held_in_squeue(1001, 1002, 1003)
        r = self.jobx("approve", "deploy", "--words", "yes")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.log_lines()[-1]["print"], aid[:12])
        self.assertTrue(all(aid[:12] in " ".join(c) for c in self.comments()))

    # -- the review's findings (fable, 2026-12-14) ---------------------------------------------------------------
    def test_review_limit_forms_refused(self):
        pb = "cd ansible && ansible-playbook site.yml --limit box-1"
        for bad, words in ((pb + " --limit all", "more than one --limit"), (pb.replace("box-1", "''"), "empty part"),
                           (pb.replace("box-1", "'!box-2'"), "only negations"),
                           (pb.replace("--limit box-1", "--tags -lbox-1"), "no --limit"),
                           (pb.replace("--limit box-1", "-bl all"), "combined short options"),
                           (pb + " -i other.ini", "inventory of its own"),
                           (pb.replace("box-1", "@hosts.txt"), "no file")):
            with self.subTest(bad=bad):
                self.tearDown()
                self.setUp()
                self.refused_chain("cd ansible && ansible-playbook site.yml --limit box-1", bad, words)

    def test_review_indirect_commands_refused(self):
        for bad, words in (("bash -c 'ansible-playbook site.yml'", "-c"), ("$(which ansible-playbook) site.yml",
                                                                           "made at run time"),
                           ("ansible all -m shell -a id", "ansible-playbook as the command"),
                           ("python3 -m ansible playbook site.yml", "ansible-playbook as the command"),
                           ("env X=1 tofu/run scratch apply-shape docs/chain.md 1", "through env"),
                           ("./tofu/run scratch destroy", "not 'destroy'"),
                           ("cd tofu && ./run scratch destroy", "not 'destroy'"),
                           ("tofu -chdir=tofu/scratch destroy", "tofu in a chain is only"),
                           ("bash tofu/run scratch destroy", "tofu in a chain is only"),
                           ("cd /tmp && true", "a chain's cd")):
            with self.subTest(bad=bad):
                self.tearDown()
                self.setUp()
                self.refused_chain("tofu/run scratch apply-shape docs/chain.md 1", bad, words)

    def test_review_a_command_not_on_main_is_refused(self):
        self.refused_chain("tofu/run scratch apply-shape docs/chain.md 1", "tools/new.sh", "tools/new.sh is not on main")

    def test_review_pinned_forms(self):
        self.cseed()
        seed = self.tmp / "seed"
        (seed / "ansible/vars").mkdir()
        (seed / "ansible/vars/x.yml").write_text("a: 1\n")
        git("add", "-A", cwd=seed)
        git("commit", "-qm", "vars", cwd=seed)
        git("push", "-q", "origin", "HEAD:main", cwd=seed)
        self.push_plan(CPLAN.replace("--limit box-1`", "--limit box-1 -e @vars/x.yml`"), "docs/chain.md")
        self.set_conf(pinned_always=["ansible/roles/"])
        r = self.cchain(seeded=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("ansible/vars/x.yml", self.manifest()["pinned"])
        self.assertIn("ansible/roles", self.manifest()["pinned"])

    def test_review_a_tasks_own_output_is_not_pinned(self):
        # found 2026-12-14: `git add <folder>` pinned the folder each task commits its result into, so the first
        # result committed stopped every later task at step 0 ("the chain changed since it was approved")
        self.cseed()
        seed = self.tmp / "seed"
        (seed / "docs/results").mkdir(parents=True)
        (seed / "docs/results/README.md").write_text("results\n")
        git("add", "-A", cwd=seed)
        git("commit", "-qm", "results", cwd=seed)
        git("push", "-q", "origin", "HEAD:main", cwd=seed)
        self.push_plan(CPLAN.replace(
            "Touches: host box-1\nAllowed: `cd ansible && ansible-playbook site.yml --limit box-1`",
            "Touches: host box-1\nTouches: file docs/results\n"
            "Allowed: `cd ansible && ansible-playbook site.yml --limit box-1`\n"
            "Allowed: `git add docs/results && git commit -m result`"), "docs/chain.md")
        r = self.cchain(seeded=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(sorted(self.manifest()["pinned"]),
                         ["ansible/roles", "ansible/site.yml", "tofu/run", "tofu/scratch"])

    def test_review_resubmit_of_an_approved_chain_after_a_pinned_change_is_held(self):
        self.cchain(approved=False)                       # submitted, then approved (lanex-chain says so)
        self.clear_rec()
        self.cchain(seeded=True)
        self.assertEqual(self.holds(), [])                # the same manifest: still the approved one
        self.push_plan("- debug: msg=two\n", "ansible/roles/r/tasks/main.yml")
        self.clear_rec()
        r = self.cchain(seeded=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("held for the owner's approval", r.stdout)
        self.assertEqual(sorted(self.holds()), ["1007", "1008", "1009"])

    # == narrow pins (lane chain-pins, 2026-12-14): the whole folders only for a chain that reaches a host =======
    def pins_conf(self):
        # requirements.yml only here: in the other chain tests a run would install collections and commit their mark
        seed = self.tmp / "seed"
        (seed / "ansible/requirements.yml").write_text("[]\n")
        git("add", "ansible/requirements.yml", cwd=seed)
        git("commit", "-qm", "requirements", cwd=seed)
        git("push", "-q", "origin", "HEAD:main", cwd=seed)
        self.set_conf(pinned_always=["ansible/requirements.yml"],
                      pinned_live=["ansible/roles", "ansible/group_vars", "ansible/requirements.yml"])

    def test_pins_a_build_chain_pins_only_what_its_commands_name(self):
        self.cseed(BPLAN)
        self.pins_conf()
        r = self.cchain(seeded=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        m = self.manifest()
        self.assertEqual(sorted(m["pinned"]), ["ansible/requirements.yml", "ansible/roles/r", "tools/t.sh"])
        self.assertEqual(m["pins"], "build")

    def test_pins_a_live_chain_pins_the_whole_folders(self):
        self.cseed()
        self.pins_conf()
        r = self.cchain(seeded=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        m = self.manifest()
        self.assertEqual(sorted(m["pinned"]), ["ansible/group_vars", "ansible/requirements.yml", "ansible/roles",
                                               "ansible/site.yml", "tofu/run", "tofu/scratch"])
        self.assertEqual(m["pins"], "live")

    def test_pins_no_pinned_live_set_keeps_the_old_way(self):
        # a host's settings unchanged (pinned_always only): every chain pins it, as before
        self.cseed(BPLAN)
        self.set_conf(pinned_always=["ansible/roles"])
        self.cchain(seeded=True)
        self.assertIn("ansible/roles", self.manifest()["pinned"])

    def test_pins_what_makes_a_step_live(self):
        for old, new in (("Needs: nothing · Limit: 10m\nAllowed: `tools/t.sh`",
                          "Needs: `box-1` (its disk) · Limit: 10m\nAllowed: `tools/t.sh`"),
                         ("Touches: file docs/records", "Touches: host box-1"),
                         ("Touches: file docs/records", "Touches: state scratch"),
                         ("Run: `tools/t.sh`", "Run: `cd ansible && ansible-playbook site.yml --check --limit box-1`"
                          "\nTouches: host box-1"),
                         ("Allowed: `tools/t.sh`", "Allowed: `tofu/run scratch apply-shape docs/chain.md 1`\n"
                          "Touches: state scratch"),
                         # a Run: line as a permission pattern, or the playbook through python: still a playbook
                         ("Run: `tools/t.sh`", "Run: `ansible-playbook:*`"),
                         ("Run: `tools/t.sh`", "Run: `cd ansible && python3 -m ansible.cli.playbook site.yml`")):
            with self.subTest(new=new):
                self.tearDown()
                self.setUp()
                self.cseed(BPLAN.replace(old, new))
                self.pins_conf()
                r = self.cchain(seeded=True)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(self.manifest()["pins"], "live")
                self.assertIn("ansible/group_vars", self.manifest()["pinned"])

    def test_pins_another_lanes_vars_and_roles_do_not_stop_a_build_chain(self):
        # the case of 2026-12-14: a build chain ran while another lane merged a host into the variables
        self.cseed(BPLAN)
        self.pins_conf()
        self.cchain(approved=False, seeded=True)
        self.push_plan("a: 2\n", "ansible/group_vars/all/main.yml")
        self.push_plan("- debug: msg=q2\n", "ansible/roles/q/tasks/main.yml")
        self.clear_rec()
        self.held_in_squeue(1001, 1002, 1003)
        r = self.jobx("approve", "deploy", "--words", "yes")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        # the lane's own vars change (another file than main's: the place merges main in, lane jobx-base)
        self.wt_commit("ansible/group_vars/all/lane.yml", "a: 3\n")
        r = self.run_job(1001)
        self.assertIn("step 0: the approved chain", r.stdout, r.stdout + r.stderr)

    def test_pins_a_named_role_still_stops_a_build_chain(self):
        self.cseed(BPLAN)
        self.pins_conf()
        self.cchain(seeded=True)
        self.wt_commit("ansible/roles/r/tasks/main.yml", "- debug: msg=changed\n")
        self.assert_step0_stop(self.run_job(1002), "ansible/roles/r/tasks/main.yml")

    def test_pins_preview_says_which(self):
        self.cseed(BPLAN)
        self.pins_conf()
        self.rules["lanex-chain"] = []
        self.rule("lanex-chain", "show", CSHOW)
        self.rule("lanex-chain", "status", "chain other (docs/x.md): done\n")
        r = self.jobx("preview", "docs/chain.md", "deploy")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("pinned (a build chain: no step reaches a host): ansible/requirements.yml, ansible/roles/r, "
                      "tools/t.sh", r.stdout)

    # == a chain's own writes at step 0 (lane chain-pins, 2026-12-14): a file an earlier step writes and a later one
    # runs (a test table a task adds its row to) is the chain's own work, not a change since the approval
    WPLAN = BPLAN.replace("Touches: file docs/records", "Writes: docs/log/*, tools/t.sh")

    def test_step0_a_file_an_earlier_step_writes_is_the_chains_own(self):
        self.cseed(self.WPLAN)
        self.cchain(seeded=True)
        self.assertIn("tools/t.sh", self.manifest()["pinned"])
        self.wt_commit("tools/t.sh", "#!/bin/sh\n# a row added\ntrue\n")
        r = self.run_job(1003)                            # Task 3, after Task 2, which writes tools/t.sh
        self.assertIn("step 0: the approved chain", r.stdout, r.stdout + r.stderr)
        self.assertIn("written by the chain itself: tools/t.sh", r.stdout)

    def test_step0_a_file_only_a_later_step_writes_still_stops(self):
        self.cseed(self.WPLAN)
        self.cchain(seeded=True)
        self.wt_commit("tools/t.sh", "#!/bin/sh\n# early\ntrue\n")
        self.assert_step0_stop(self.run_job(1001), "tools/t.sh")      # Task 1 runs before Task 2 writes it

    def test_step0_a_written_file_main_changed_too_stops(self):
        self.cseed(self.WPLAN)
        self.cchain(seeded=True)
        self.push_plan("#!/bin/sh\n# another lane\ntrue\n", "tools/t.sh")
        # the same text in the lane (no conflict when the place merges main in, lane jobx-base)
        self.wt_commit("tools/t.sh", "#!/bin/sh\n# another lane\ntrue\n")
        r = self.run_job(1003)
        self.assert_step0_stop(r, "tools/t.sh")
        self.assertNotIn("written by the chain itself", r.stdout)

    def test_review_approved_with_no_manifest_is_held(self):
        # a chain approved before its manifest (lanex-chain approve by hand, or before Task 5): held for jobx approve
        r = self.cchain()
        self.assertIn("approved under no manifest", r.stdout)
        self.assertEqual(sorted(self.holds()), ["1001", "1002", "1003"])

    def test_review_resubmit_unchanged_stays_approved(self):
        self.cchain(approved=False)
        self.clear_rec()
        self.cchain(seeded=True)
        self.assertEqual(self.holds(), [])

    def test_review_single_task_of_an_approved_chain_carries_the_approval(self):
        self.cchain()
        self.rule("lanex-chain", "status --lane", "")
        self.rules["lanex-chain"] = [{"match": "status", "out": "chain deploy (docs/chain.md): approved\nTask 1: open\n"
                                      "Task 2: open\nTask 3: open\n", "rc": 0, "sleep": 0}]
        self.write_rules()
        r = self.jobx("submit", "docs/chain.md", "2")
        self.assertEqual(r.returncode, 0, r.stderr)
        new = self.submitted()[-1]
        self.assertEqual((self.spec(new)["approval"], self.spec(new)["step"]), (self.spec(1001)["approval"], 1))
        self.push_plan(CPLAN.replace("--limit box-1", "--limit box-1,box-2").replace(
            "Touches: host box-1", "Touches: host box-1\nTouches: host box-2"), "docs/chain.md")
        r = self.jobx("submit", "docs/chain.md", "2")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("not the one the chain deploy was approved with", r.stderr)

    def test_review_commits_left_by_a_stop_are_read_again(self):
        self.cchain()
        self.wt_commit("ansible/host_vars/x.yml", "x: 1\n")     # left in the worktree (not pushed)
        self.claude_ok(permission_denials=[])
        r = self.run_job(1003)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        stops = [c for c in self.calls("lanex-chain") if c[:1] == ["stop"]]
        self.assertTrue(stops and "ansible/host_vars/x.yml" in stops[0][1], stops)

    def test_review_touches_in_backticks(self):
        r = self.cchain(plan=CPLAN.replace("Touches: host box-1", "Touches: host `box-1`"))
        self.assertEqual(r.returncode, 0, r.stderr)


    # == jobx ask: a question as a small read-only job (the lab's credit plan, Task 9) ============================
    QUESTION = 'which node is "admin" on?\nsay it $(touch /tmp/pwned) `id`; and why'

    def ask(self, *args, **kw):
        r = self.jobx("ask", *args, **kw)
        return r

    def ask_key(self, *args, question="which node is admin on", **block):
        if block:
            self.set_conf(credit={**self.CREDIT_RUN, **block})
        r = self.ask(question, *args)
        self.assertEqual(r.returncode, 0, r.stderr)
        job = self.submitted()[-1]
        key = self.key_of(job)
        self.clear_rec()
        return job, key

    def ask_spec(self, key):
        return json.loads((self.rulesdir / f"{key}.job.json").read_text())

    def ask_settings(self, key):
        return json.loads((self.rulesdir / f"{key}.json").read_text())

    def ask_wt(self):
        return self.repos / "repo-ask"

    def test_ask_submits_one_claude_job_not_held(self):
        r = self.ask(self.QUESTION)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.submitted(), [1001])
        self.assertEqual(self.holds(), [])
        args = json.loads((self.rec / "sbatch.1001.args").read_text())
        self.assertNotIn("--hold", args)
        script = self.script(1001)
        self.assertIn("#SBATCH --job-name=ask:which-node-is-admin-on", script)
        self.assertIn("#SBATCH --time=15", script)                  # 10 minutes and the margin
        self.assertIn("#SBATCH --licenses=session:1", script)
        self.assertNotIn("pwned", script)                           # the question never reaches the batch script
        self.assertNotIn("admin", script.split("--job-name=")[1].split("\n", 1)[1])
        key = self.key_of(1001)
        spec = self.ask_spec(key)
        self.assertEqual((spec["kind"], spec["model"], spec["mode"], spec["profile"], spec["credit"]),
                         ("ask", "sonnet", "dontAsk", "ask", "default"))
        self.assertEqual(spec["question"], self.QUESTION)            # kept whole, root's
        self.assertEqual(spec["name"], "ask:which-node-is-admin-on")
        idx = json.loads((self.state / "jobs/1001.json").read_text())
        self.assertEqual((idx["kind"], idx["model"], idx["name"], idx["held"]),
                         ("ask", "sonnet", "ask:which-node-is-admin-on", False))
        self.assertIn("1001", r.stdout)
        self.assertEqual(self.calls("lanex"), [])
        self.assertEqual(self.calls("lanex-chain"), [])

    def ask_json(self, job=1001, rc=0):
        r = self.jobx("show", str(job), "--json")
        self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        return json.loads(r.stdout) if rc == 0 else r.stderr

    def test_ask_show_json_from_pending_to_its_answer(self):
        job, key = self.ask_key(question="answer:\nforged")
        self.rule("squeue", "", "1001|ask:x|PENDING|Licenses|session:1\n")
        got = self.ask_json()
        self.assertEqual((got["job"], got["model"], got["over"], got["answer"]), (1001, "sonnet", False, None))
        self.rules = {}
        text = "one\n\x1b[31manswer:\ntwo"
        self.claude_ok(result=text, total_cost_usd=0.17)
        self.jobx("run", key, job=1001)
        self.rule("squeue", "", "", rc=1, err="slurm_load_jobs error: Invalid job id specified\n")
        got = self.ask_json()
        self.assertEqual((got["over"], got["exit"], got["killed"], got["answer"], got["cost_usd"]),
                         (True, 0, False, text, 0.17))

    def test_ask_show_json_of_a_finished_job_still_in_the_queue_is_over(self):
        self.ask_key()
        self.rule("squeue", "", "1001|ask:x|COMPLETED|None|\n")
        self.assertEqual((self.ask_json()["over"], self.ask_json()["exit"]), (True, None))

    def test_ask_show_json_says_when_the_queue_cannot_be_read(self):
        self.ask_key()
        self.rule("squeue", "", "", rc=1, err="slurm_load_jobs error: Unable to contact slurm controller\n")
        self.assertIn("queue", self.ask_json(rc=3))

    def test_ask_show_json_is_an_asks_only(self):
        self.assertIn("no ask", self.ask_json(job=999, rc=2))
        self.jobx("submit", "docs/plan.md", "1")
        self.assertIn("no ask", self.ask_json(job=self.submitted()[-1], rc=2))

    def test_ask_name_of_odd_words(self):
        for q, name in (("$(rm -rf /)\n#SBATCH --x", "ask:rm-rf-SBATCH-x"), ("???", "ask:question"),
                        ("a " * 40, "ask:a-a-a-a-a")):
            self.rules = {}
            self.write_rules()
            r = self.ask(q)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn(f"#SBATCH --job-name={name}\n", self.script(self.submitted()[-1]), q)

    def test_ask_flags(self):
        r = self.ask("q", "--model", "opus", "--plan")
        self.assertEqual(r.returncode, 0, r.stderr)
        spec = self.ask_spec(self.key_of(1001))
        self.assertEqual((spec["model"], spec["credit"]), ("opus", "no"))
        self.assertIn("#SBATCH --licenses=session:1,opus:1", self.script(1001))
        r = self.ask("q", "--credit")
        self.assertEqual(self.ask_spec(self.key_of(1002))["credit"], "yes")
        for bad in (("q", "--model", "haiku"), ("q", "--credit", "--plan"), ("--model", "sonnet"), ("",),
                    ("q", "--repo", "../x"), ("q", "--repo", "nothere"), ("q", "--model")):
            r = self.ask(*bad)
            self.assertEqual(r.returncode, 2, (bad, r.stderr))
        self.assertEqual(self.submitted(), [1001, 1002])

    def test_ask_words_without_quotes_are_one_question(self):
        self.assertEqual(self.ask("which", "node", "--model", "opus").returncode, 0)
        self.assertEqual(self.ask_spec(self.key_of(1001))["question"], "which node")

    def test_ask_refused_inside_a_job(self):
        r = self.ask("q", job=77)
        self.assertEqual(r.returncode, 1)
        self.assertIn("refuses inside a job", r.stderr)
        (self.tmp / "cgroup").write_text("0::/system.slice/slurmstepd.scope/job_5/step_batch/user/task_0\n")
        self.assertEqual(self.ask("q").returncode, 1)
        self.assertEqual(self.submitted(), [])

    def test_ask_refused_on_the_plan_while_a_pause_stands(self):
        until = (datetime.datetime.now(datetime.UTC) + datetime.timedelta(hours=2)).isoformat()
        self.state.mkdir(parents=True, exist_ok=True)
        (self.state / "pause").write_text(json.dumps({"until": until}))
        r = self.ask("q", "--plan")
        self.assertEqual(r.returncode, 1)
        self.assertIn("the owner's pause", r.stderr)
        self.assertEqual(self.submitted(), [])
        self.set_conf(credit=self.CREDIT_RUN)
        self.assertEqual(self.ask("q").returncode, 0, "without --plan the credit may still take it")

    def test_ask_rules_file(self):
        self.set_conf(ask_allow=["ssh admin labx-credit status", "storex status"])
        _, key = self.ask_key()
        st = self.ask_settings(key)
        allow, deny = st["permissions"]["allow"], st["permissions"]["deny"]
        # no git allow line: `git log --output=<file>` writes, and a text deny is passed (`echo ... | xargs git log`):
        # git's reads are Claude Code's own read-only forms, which check the flags (the reviewer, Task 9)
        self.assertFalse([a for a in allow if a.startswith("Bash(git")], allow)
        self.assertIn("Bash(xargs *)", deny)                        # xargs adds words to an exact line
        self.assertIn("Bash(xargs)", deny)
        for want in ("Read", "Grep", "Glob", "Bash(jobx queue)",
                     "Bash(jobx queue *)", "Bash(jobx show *)", "Bash(jobx history *)", "Bash(lanex)",
                     "Bash(lanex show *)", "Bash(lanex-chain status *)", "Bash(ssh admin labx-credit status)",
                     "Bash(storex status)"):
            self.assertIn(want, allow)
        for tool in ("Edit", "Write", "NotebookEdit"):
            self.assertNotIn(tool, allow)
            self.assertIn(tool, deny)
        self.assertFalse([a for a in allow if a.startswith(("Edit(", "Write("))], allow)
        self.assertIn("Bash(git *--output*)", deny)                 # git log/show/diff write a file by --output
        for d in json.loads(self.conf.read_text())["deny"]:
            self.assertIn(d, deny)                                   # the board's deny list as for every job
        self.assertNotIn("apiKeyHelper", st)

    def test_ask_allow_lines_are_exact_commands(self):
        for line in ("ssh admin *", "storex status; rm -rf x", "storex status && true", "a | b", "a > /tmp/x",
                     "a $(b)", "a `b`", "a\nb", "Edit(./x)", "Write(/etc/x)", "sbatch x", "sudo rm x", "",
                     "X=1 sudo y", "time rm x", "builtin x", "xargs x"):
            self.set_conf(ask_allow=[line])
            r = self.ask("q")
            self.assertEqual(r.returncode, 2, (line, r.stderr))
            self.assertIn("ask_allow", r.stderr, line)
        self.assertEqual(self.submitted(), [])

    def test_ask_a_question_reaches_claude_as_one_argument(self):
        _, key = self.ask_key(question=self.QUESTION)
        self.claude_ok(result="It is on node-1.\nRead: the cluster's list.")
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        c = self.calls("claude")[0]
        message = c[c.index("-p") + 1]
        self.assertTrue(message.endswith("\n" + self.QUESTION), message)
        self.assertIn("nobody can be asked", message)
        self.assertIn("change nothing", message)
        for flag, value in (("--model", "sonnet"), ("--permission-mode", "dontAsk"), ("--max-turns", "30"),
                            ("--max-budget-usd", "1"), ("--setting-sources", "user"),
                            ("--settings", str(self.rulesdir / f"{key}.json"))):
            self.assertEqual(c[c.index(flag) + 1], value, flag)

    def test_ask_place_is_the_asks_worktree_detached_at_main(self):
        _, key = self.ask_key()
        self.claude_ok()
        r = self.jobx("run", key, job=1001)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        wt = self.ask_wt()
        env = [json.loads(line) for line in (self.rec / "claude.env").read_text().splitlines()]
        self.assertEqual(env[0]["cwd"], str(wt))
        self.assertEqual(subprocess.run(["git", "symbolic-ref", "-q", "HEAD"], cwd=wt).returncode, 1)  # detached
        self.push_plan(PLAN + "\nmore\n")                           # main moves
        (wt / "left.txt").write_text("x")                           # something left in it
        (wt / "docs/plan.md").write_text("changed")
        _, key = self.ask_key()
        self.claude_ok()
        r = self.jobx("run", key, job=1002)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        main = subprocess.run(["git", "rev-parse", "origin/main"], cwd=self.clone, capture_output=True,
                              text=True).stdout.strip()
        self.assertEqual(self.head("HEAD", wt), main)
        self.assertEqual(subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"], cwd=wt,
                                        capture_output=True, text=True).stdout, "")
        self.assertIn("left.txt", r.stdout)                         # what was dropped is said
        # no lane, no claim, no gate, no push
        self.assertEqual(self.calls("lanex"), [])
        self.assertEqual(self.calls("lanex-chain"), [])
        heads = subprocess.run(["git", "ls-remote", "--heads", "origin"], cwd=self.clone, capture_output=True,
                               text=True).stdout
        self.assertEqual([x.split()[1] for x in heads.splitlines()], ["refs/heads/main"])
        self.assertFalse((self.repos / f"repo-{LANE}").exists())

    def test_ask_two_at_once(self):
        _, k1 = self.ask_key()
        _, k2 = self.ask_key()
        self.rule("claude", "", json.dumps({**RESULT, "result": "yes"}), sleep=1)
        env_runs = []
        for job, key in ((1001, k1), (1002, k2)):
            env = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "ANTHROPIC_"))}
            env.update(PATH=f"{self.fakes}:{env['PATH']}", JOBX_CONF=str(self.conf), FAKE_RULES=str(self.rules_path),
                       STUB_REC=str(self.rec), SLURM_JOB_ID=str(job), FAKE_RUN_KEY=key,
                       FAKE_RULES_DIR=str(self.rulesdir))
            env_runs.append(subprocess.Popen([sys.executable, str(TOOL), "run", key], env=env, stdout=subprocess.PIPE,
                                             stderr=subprocess.PIPE, text=True, stdin=subprocess.DEVNULL))
        for p in env_runs:
            out, err = p.communicate(timeout=60)
            self.assertEqual(p.returncode, 0, out + err)
        cwds = {json.loads(line)["cwd"] for line in (self.rec / "claude.env").read_text().splitlines()}
        self.assertEqual(cwds, {str(self.ask_wt())})
        self.assertEqual(len(self.calls("claude")), 2)

    def test_ask_answer_kept_shown_listed_and_hooked(self):
        hooks = self.tmp / "hooks"
        hooks.mkdir()
        (hooks / "h").write_text(f"#!/bin/sh\ncat >> {self.tmp}/hook.out\n")
        (hooks / "h").chmod(0o755)
        job, key = self.ask_key()
        answer = "It is on node-1.\n\nRead: `pvesh get /cluster/resources` on node-1."
        self.claude_ok(result=answer, total_cost_usd=0.12)
        r = self.jobx("run", key, job=job)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        res = json.loads((self.state / f"{job}/result.json").read_text())
        self.assertEqual(res["answer"], answer)
        self.assertNotIn("verdict", res)                            # an ask has no verdict
        self.assertEqual((self.tmp / "hook.out").read_text(),
                         f"answer {job} ask:which-node-is-admin-on: It is on node-1.\n")
        self.rule("sacct", f"-j {job}", f"{job}|ask:which-node-is-admin-on|COMPLETED|0:0|00:01:00||\n")
        self.rule("sacct", "-S", f"{job}|ask:which-node-is-admin-on|COMPLETED|0:0|00:01:00|2026-12-12T10:00:00|\n")
        show = self.jobx("show", str(job)).stdout
        self.assertIn("ask: which node is admin on", show)
        self.assertIn("answer:\n  It is on node-1.\n\n  Read: `pvesh get /cluster/resources` on node-1.", show)
        self.assertIn("$0.12 plan", show)
        hist = self.jobx("history").stdout
        line = [x for x in hist.splitlines() if x.lstrip().startswith(str(job))][0]
        self.assertIn("ask sonnet", line)
        self.assertIn("It is on node-1.", line)
        self.assertIn("$0.12 plan", line)

    # -- an ask behind a wall (ask_wall; the lab's credit plan, Task 11) ------------------------------------------
    def walled(self, left=3600, **kw):
        """The settings with a wall, and a login file whose access token has `left` seconds to go."""
        self.login = self.tmp / "login.json"
        self.put_login("tok-1", left)
        self.set_conf(ask_wall=["wall", "--rw", "{own}", "--ro", "{clone}", "--at={place}", "--ro", "{state}", "--"],
                      ask_login=str(self.login), ask_env=["STUB_REC", "FAKE_RULES"], **kw)

    def put_login(self, token, left):
        self.login.write_text(json.dumps({"claudeAiOauth": {
            "accessToken": token, "refreshToken": "refresh-secret", "expiresAt": int((time.time() + left) * 1000)}}))

    def walls(self):
        p = self.rec / "wall.env"
        return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []

    def test_ask_wall_stands_before_claude_with_its_places(self):
        self.walled()
        job, key = self.ask_key()
        self.claude_ok(result="yes")
        r = self.jobx("run", key, job=job)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        own = f"{self.state}-walls/{job}"
        w = self.calls("wall")[0]
        self.assertEqual(w[:w.index("--") + 2], ["--rw", own, "--ro", str(self.clone), f"--at={self.ask_wt()}", "--ro",
                                                 str(self.state), "--", "claude"])
        self.assertEqual(len(self.calls("claude")), 1)
        self.assertIn("behind the wall", r.stdout)

    def test_ask_wall_login_goes_in_by_a_pipe_alone(self):
        self.walled()
        job, key = self.ask_key()
        self.claude_ok(result="yes")
        r = self.jobx("run", key, job=job, env_extra={"SSH_AUTH_SOCK": "/run/agent", "SOME_TOKEN": "s3cret"})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        w = self.walls()[0]
        self.assertEqual(w["fds"], {"CLAUDE_CODE_OAUTH_TOKEN_FILE_DESCRIPTOR": "tok-1"})
        self.assertEqual(w["env"]["CLAUDE_CONFIG_DIR"], f"{self.state}-walls/{job}/claude")
        self.assertEqual(w["env"]["GIT_OPTIONAL_LOCKS"], "0")
        for name in ("SSH_AUTH_SOCK", "SOME_TOKEN", "JOBX_CONF"):
            self.assertNotIn(name, w["env"])
        said = json.dumps([w["env"], self.calls("wall")]) + r.stdout + "".join(
            p.read_text() for d in (self.state / str(job), pathlib.Path(f"{self.state}-walls/{job}"))
            for p in d.rglob("*") if p.is_file())
        for secret in ("tok-1", "refresh-secret"):
            self.assertNotIn(secret, said)

    def test_ask_wall_an_old_login_is_renewed_outside_first(self):
        self.walled(left=60)
        job, key = self.ask_key()
        fresh = json.dumps({"claudeAiOauth": {"accessToken": "tok-2", "expiresAt": int((time.time() + 9000) * 1000)}})
        self.rule("claude", "--no-session-persistence", "ok")
        self.rules["claude"][0]["sh"] = f"printf %s {shlex.quote(fresh)} > {self.login}"
        self.rule("claude", "", json.dumps({**RESULT, "result": "yes"}))
        r = self.jobx("run", key, job=job)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual([x["fds"] for x in self.walls()], [{"CLAUDE_CODE_OAUTH_TOKEN_FILE_DESCRIPTOR": "tok-2"}])
        self.assertIn("login renewed", r.stdout)

    def test_ask_wall_without_a_login_runs_nothing(self):
        for state in ("gone", "odd", "old"):
            self.walled(left=60)
            job, key = self.ask_key()
            if state == "gone":
                self.login.unlink()
            elif state == "odd":
                self.login.write_text("[1]")
            r = self.jobx("run", key, job=job)
            self.assertEqual(r.returncode, 1, (state, r.stdout + r.stderr))
            self.assertEqual(self.calls("wall"), [], state)
            self.assertIn("login", r.stdout + r.stderr, state)

    def test_ask_wall_gone_runs_nothing(self):
        self.walled()
        self.set_conf(ask_wall=["no-such-wall", "--"])
        job, key = self.ask_key()
        r = self.jobx("run", key, job=job)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual(self.calls("claude"), [])
        self.assertIn("no-such-wall", r.stdout + r.stderr)

    def test_ask_wall_that_is_no_list_of_words_submits_nothing(self):
        for wall in ("bwrap", [], ["bwrap", 3], ["bwrap", "{home}"]):
            self.set_conf(ask_wall=wall)
            r = self.ask("why")
            self.assertEqual(r.returncode, 2, (wall, r.stderr))
            self.assertIn("ask_wall", r.stderr)
        self.assertEqual(self.submitted(), [])

    def test_ask_wall_the_queue_and_the_lanes_are_written_down_before(self):
        self.walled()
        job, key = self.ask_key()
        self.rule("lanex", "", "LANE a running\n")
        self.rule("lanex-chain", "status", "", rc=3, err="the board is away\n")
        self.claude_ok(result="yes")
        r = self.jobx("run", key, job=job)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        now = pathlib.Path(f"{self.state}-walls/{job}/now")
        self.assertEqual((now / "lanes.txt").read_text(), "LANE a running\n")
        self.assertIn("the board is away", (now / "chains.txt").read_text())
        self.assertTrue((now / "queue.txt").exists() and (now / "history.txt").exists())
        c = self.calls("claude")[0]
        message = c[c.index("-p") + 1]
        self.assertIn(str(now), message)
        self.assertTrue(message.endswith("\nwhich node is admin on"), message)

    def test_ask_wall_on_the_credit_the_key_goes_in_by_the_pipe(self):
        self.walled(credit={**self.CREDIT_RUN, "key_helper": str(self.fakes / "key-helper")})
        job, key = self.ask_key()
        self.rule("credit-reserve", "", "r-5\n")
        self.rule("key-helper", "", "the-key\n")
        self.claude_ok(result="yes", total_cost_usd=0.09)
        r = self.jobx("run", key, job=job)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.walls()[0]["fds"], {"CLAUDE_CODE_API_KEY_FILE_DESCRIPTOR": "the-key"})
        # the helper can't run behind the wall: the rules file is the one without it
        self.assertEqual(self.settings_of(self.calls("claude")[0]), str(self.rulesdir / f"{key}.json"))
        self.assertEqual(self.calls("credit-settle")[0][:2], ["r-5", "0.0900"])
        self.assertNotIn("the-key", r.stdout)

    def test_ask_wall_a_key_helper_that_fails_is_the_plan_once(self):
        self.walled(credit={**self.CREDIT_RUN, "key_helper": str(self.fakes / "key-helper")})
        job, key = self.ask_key()
        self.rule("credit-reserve", "", "r-5\n")
        self.rule("key-helper", "", "", rc=1, err="no vault\n")
        self.claude_ok(result="yes", total_cost_usd=0.2)
        r = self.jobx("run", key, job=job)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual([x["fds"] for x in self.walls()], [{"CLAUDE_CODE_OAUTH_TOKEN_FILE_DESCRIPTOR": "tok-1"}])
        self.assertEqual(self.calls("credit-settle")[0][:2], ["r-5", "0.0000"])

    def test_ask_wall_a_forged_record_moves_nothing(self):
        # a tool behind the wall can write into the run's output by /proc: what it says is never more than an answer
        text = "usage limit reached|4102444800"
        for n, (rc, cost) in enumerate(((1, 900), (1, -5), (143, 0.1))):
            self.walled(credit=self.CREDIT_RUN)
            job, key = self.ask_key("--plan")
            self.rules["claude"] = [{"match": "", "out": json.dumps({**RESULT, "result": text, "is_error": True,
                                     "total_cost_usd": cost}), "rc": rc, "sleep": 0, "err": ""}]
            self.write_rules()
            r = self.jobx("run", key, job=job)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertFalse((self.state / "limit").exists(), r.stdout)
            last = json.loads((self.state / "ledger").read_text().splitlines()[-1])
            self.assertEqual((last["job"], last["booked"]), (job, (1, 0, 1)[n]))

    def test_ask_wall_the_credit_refused_is_never_told_to_the_ledger(self):
        self.walled(credit={**self.CREDIT_RUN, "key_helper": str(self.fakes / "key-helper")})
        job, key = self.ask_key()
        self.rule("credit-reserve", "", "r-5\n")
        self.rule("key-helper", "", "the-key\n")
        self.claude_ok(result="credit balance is too low", is_error=True, total_cost_usd=0)
        self.jobx("run", key, job=job)
        self.assertEqual(self.calls("credit-exhausted"), [])

    def test_ask_wall_a_login_nobody_took_is_a_fail(self):
        self.walled()
        job, key = self.ask_key()
        self.claude_ok(result="yes")
        r = self.jobx("run", key, job=job, env_extra={"WALL_LEAVES": "1"})
        self.assertEqual(r.returncode, 0, r.stdout)          # the name is not in ask_env: the stand-in read the pipe
        self.set_conf(ask_env=["STUB_REC", "FAKE_RULES", "WALL_LEAVES"])
        job, key = self.ask_key()
        r = self.jobx("run", key, job=job, env_extra={"WALL_LEAVES": "1"})
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("did not take the login", r.stdout)

    def test_ask_wall_emptied_after_the_submit_runs_nothing(self):
        for wall in ([], ""):
            self.walled()
            job, key = self.ask_key()
            self.set_conf(ask_wall=wall)
            r = self.jobx("run", key, job=job)
            self.assertNotEqual(r.returncode, 0, r.stdout)
            self.assertEqual(self.calls("claude"), [])

    def test_ask_walled_wants_a_wall(self):
        r = self.ask("why", "--walled")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("no wall", r.stderr)
        self.assertEqual(self.submitted(), [])
        self.walled()
        job, key = self.ask_key("--walled")
        self.set_conf(ask_wall=None)                          # taken away before it starts
        r = self.jobx("run", key, job=job)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertEqual(self.calls("claude"), [])

    def test_ask_wall_its_folder_is_new_and_claudes_part_goes_after(self):
        self.walled()
        job, key = self.ask_key()
        own = pathlib.Path(f"{self.state}-walls/{job}")
        own.mkdir(parents=True)
        (own / "now").symlink_to(self.tmp)                    # an older job of this number left it
        self.claude_ok(result="yes")
        r = self.jobx("run", key, job=job)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse((own / "now").is_symlink())
        self.assertFalse((self.tmp / "lanes.txt").exists())
        self.assertFalse((own / "claude").exists())

    def test_a_task_has_no_wall(self):
        self.walled()
        key = self.submit_and_key("1", in_chain=False)
        self.claude_ok(result="done\nverdict: pass")
        self.jobx("run", key, job=1001)
        self.assertEqual(self.calls("wall"), [])
        self.assertEqual(len(self.calls("claude")), 1)

    def test_ask_on_the_credit_with_tool_ask(self):
        self.set_conf(credit=self.CREDIT_RUN)
        job, key = self.ask_key()
        self.rule("credit-reserve", "", "r-5\n")
        self.claude_ok(result="yes", total_cost_usd=0.09)
        r = self.jobx("run", key, job=job)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.calls("credit-reserve"),
                         [["--via", "admin", "ask", "1.00", "--what", f"ask#{job}", "--model", "sonnet", "--default"]])
        self.assertEqual(self.settings_of(self.calls("claude")[0]), str(self.rulesdir / f"{key}.credit.json"))
        self.assertEqual(self.calls("credit-settle"), [["r-5", "0.0900", "--model", "sonnet", "--what", f"ask#{job}"]])
        cr = json.loads((self.rulesdir / f"{key}.credit.json").read_text())
        self.assertEqual(cr["apiKeyHelper"], self.CREDIT_RUN["key_helper"])
        self.assertEqual(cr["permissions"], self.ask_settings(key)["permissions"])
        self.assertIn("$0.09 credit", self.jobx("show", str(job)).stdout)

    def test_ask_on_the_plan_past_the_cap_runs(self):
        self.ledger_today(41)
        job, key = self.ask_key("--plan")
        self.claude_ok(result="yes")
        r = self.jobx("run", key, job=job)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(len(self.calls("claude")), 1)

    def test_ask_on_the_plan_while_a_pause_stands_is_not_put_back(self):
        job, key = self.ask_key()
        until = (datetime.datetime.now(datetime.UTC) + datetime.timedelta(hours=2)).isoformat()
        (self.state / "pause").write_text(json.dumps({"until": until}))
        r = self.jobx("run", key, job=job)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual(self.calls("claude"), [])
        self.assertEqual(self.calls("sbatch"), [])                  # never put back: a late answer is no answer
        self.assertIn("the owner's pause", r.stdout)

    def test_ask_a_denied_call_does_not_end_the_run(self):
        job, key = self.ask_key()
        self.claude_ok(result="I could not read it: `ssh node-1 x` was denied.", permission_denials=DENIED)
        r = self.jobx("run", key, job=job)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        res = json.loads((self.state / f"{job}/result.json").read_text())
        self.assertEqual(len(res["permission_denials"]), 1)
        self.assertIn("could not read it", res["answer"])

    def test_ask_an_error_result_is_a_fail(self):
        job, key = self.ask_key()
        self.claude_ok(is_error=True, subtype="error_max_turns", result="")
        self.assertEqual(self.jobx("run", key, job=job).returncode, 1)

    def pty_ask(self, *args, sigint_after=None):
        import pty
        import signal
        import time
        master, slave = pty.openpty()
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "ANTHROPIC_"))}
        env.update(PATH=f"{self.fakes}:{env['PATH']}", JOBX_CONF=str(self.conf), FAKE_RULES=str(self.rules_path),
                   STUB_REC=str(self.rec))
        p = subprocess.Popen([sys.executable, str(TOOL), "ask", *args], env=env, stdout=slave, stderr=slave,
                             stdin=subprocess.DEVNULL)
        os.close(slave)
        if sigint_after:
            time.sleep(sigint_after)
            p.send_signal(signal.SIGINT)
        p.wait(timeout=30)
        out = b""
        while True:
            try:
                chunk = os.read(master, 65536)
            except OSError:
                break
            if not chunk:
                break
            out += chunk
        os.close(master)
        return p.returncode, out.decode(errors="replace").replace("\r\n", "\n")

    def test_ask_on_a_terminal_waits_and_prints_the_answer(self):
        self.set_conf(ask_poll_seconds=0.2)
        (self.state / "1001").mkdir(parents=True)
        (self.state / "1001/result.json").write_text(json.dumps({"job": 1001, "kind": "ask", "exit": 0,
                                                                  "answer": "It is on node-2.", "paid": [
                                                                      {"paid": "credit", "cost": 0.1}]}))
        rc, out = self.pty_ask("which node")
        self.assertEqual(rc, 0, out)
        self.assertIn("answer:\n  It is on node-2.", out)
        self.assertIn("$0.1 credit", out)

    def test_ask_on_a_terminal_ctrl_c_leaves_the_job(self):
        self.set_conf(ask_poll_seconds=0.2)
        self.rule("squeue", "", "1001|ask:q|RUNNING|None|\n")
        rc, out = self.pty_ask("q", sigint_after=1.5)
        self.assertIn("jobx show 1001", out)
        self.assertEqual(self.calls("scancel"), [])
        self.assertEqual(rc, 0, out)

    def test_ask_no_wait_prints_the_number(self):
        self.set_conf(ask_poll_seconds=0.2)
        self.rule("squeue", "", "1001|ask:q|RUNNING|None|\n")
        rc, out = self.pty_ask("q", "--no-wait")
        self.assertEqual(rc, 0, out)
        self.assertIn("jobx show 1001", out)
        self.assertNotIn("answer:", out)

    def test_ask_lane_named_ask_is_refused(self):
        r = self.jobx("submit", "docs/plan.md", "1", "--lane", "ask")
        self.assertEqual(r.returncode, 2)
        self.assertIn("asks' worktree", r.stderr)

    def test_ask_place_refuses_a_worktree_that_is_not_the_asks(self):
        git("worktree", "add", "-q", "-b", "ask-work", str(self.ask_wt()), "origin/main", cwd=self.clone)
        (self.ask_wt() / "work.txt").write_text("someone's work")
        job, key = self.ask_key()
        self.claude_ok()
        r = self.jobx("run", key, job=job)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertTrue((self.ask_wt() / "work.txt").exists())
        self.assertEqual(self.calls("claude"), [])
        self.assertIn("not the asks' worktree", r.stderr)

    def test_ask_place_drops_ignored_files_and_names_the_commit(self):
        _, key = self.ask_key()
        self.claude_ok()
        self.assertEqual(self.jobx("run", key, job=1001).returncode, 0)
        (self.ask_wt() / ".git-info-exclude-test").write_text("")
        excl = subprocess.run(["git", "rev-parse", "--git-path", "info/exclude"], cwd=self.ask_wt(),
                              capture_output=True, text=True).stdout.strip()
        pathlib.Path(self.ask_wt(), excl).parent.mkdir(parents=True, exist_ok=True)
        pathlib.Path(self.ask_wt(), excl).write_text("ignored.txt\n")
        (self.ask_wt() / "ignored.txt").write_text("x")
        _, key = self.ask_key()
        r = self.jobx("run", key, job=1002)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse((self.ask_wt() / "ignored.txt").exists())
        main = self.head("origin/main", self.clone)
        self.assertIn(f"at origin/main {main[:12]}", r.stdout)

    def test_ask_runs_git_with_no_hooks_fsmonitor_or_external_diff(self):
        _, key = self.ask_key()
        self.claude_ok()
        self.assertEqual(self.jobx("run", key, job=1001).returncode, 0)
        env = json.loads((self.rec / "claude.genv").read_text().splitlines()[0])
        self.assertEqual(env.get("GIT_OPTIONAL_LOCKS"), "0")
        pairs = {env[f"GIT_CONFIG_KEY_{i}"]: env[f"GIT_CONFIG_VALUE_{i}"] for i in range(int(env["GIT_CONFIG_COUNT"]))}
        self.assertEqual(pairs.get("core.hooksPath"), "/dev/null")
        self.assertEqual(pairs.get("core.fsmonitor"), "false")
        self.assertEqual(pairs.get("diff.external"), "")

    def test_ask_with_no_credit_to_take_it_is_the_plans_at_submit(self):
        until = (datetime.datetime.now(datetime.UTC) + datetime.timedelta(hours=2)).isoformat()
        self.state.mkdir(parents=True, exist_ok=True)
        (self.state / "pause").write_text(json.dumps({"until": until}))
        self.assertEqual(self.ask("q").returncode, 1)                       # no credit block
        self.set_conf(credit=self.CREDIT_RUN)
        self.assertEqual(self.ask("q", "--model", "opus").returncode, 1)    # opus is not in credit.models
        self.assertEqual(self.ask("q").returncode, 0)                       # sonnet: the credit may take it
        self.assertEqual(self.ask("q", "--model", "opus", "--credit").returncode, 0)

    def test_ask_failed_has_its_own_hook_word(self):
        hooks = self.tmp / "hooks"
        hooks.mkdir()
        (hooks / "h").write_text(f"#!/bin/sh\ncat >> {self.tmp}/hook.out\n")
        (hooks / "h").chmod(0o755)
        job, key = self.ask_key()
        self.claude_ok(is_error=True, result="")
        self.assertEqual(self.jobx("run", key, job=job).returncode, 1)
        self.assertTrue((self.tmp / "hook.out").read_text().startswith(f"ask-fail {job} ask:"))

    def test_ask_question_length_and_control_characters(self):
        self.assertEqual(self.ask("x" * 4001).returncode, 2)
        job, key = self.ask_key()
        self.claude_ok(result="\x1b]0;owned\x07It is\x1b[31m red")
        self.assertEqual(self.jobx("run", key, job=job).returncode, 0)
        show = self.jobx("show", str(job)).stdout
        self.assertNotIn("\x1b", show)
        self.assertIn("It is red", show.replace("[31m", ""))

    def test_ask_wait_ends_when_the_job_is_completed_in_the_queue(self):
        self.set_conf(ask_poll_seconds=0.2)
        self.rule("squeue", "", "1001|ask:q|COMPLETED|None|\n")
        rc, out = self.pty_ask("q")
        self.assertEqual(rc, 0, out)
        self.assertIn("ask: q", out)

    def test_ask_wait_says_when_the_queue_cannot_be_read(self):
        self.set_conf(ask_poll_seconds=0.2)
        self.rule("squeue", "", "", rc=1, err="slurm_load_jobs error")
        rc, out = self.pty_ask("q")
        self.assertIn("the queue can't be read", out)
        self.assertIn("jobx show 1001", out)

if __name__ == "__main__":
    unittest.main(verbosity=1)
