#!/usr/bin/env bash
# Runs bin/jobx's offline tests (tests/jobx_test.py: stand-ins for Slurm, claude, lanex and sudo on the PATH; real git
# repositories in a temporary folder). Why: ./test runs tests/*_test.sh only, and jobx's tests are Python.
# They cannot pass inside a Slurm job (jobx refuses there, by its own cgroup: a fence); run them outside one.
# Usage: tests/jobx_test.sh (or ./test). Exit codes: 0 all pass, 1 a failure, 2 no python3.
set -u
cd "$(dirname "$0")/.." || exit 2
command -v python3 > /dev/null || { echo "jobx_test: no python3 on the PATH"; exit 2; }
out=$(python3 tests/jobx_test.py 2>&1)
rc=$?
if [ "$rc" -ne 0 ]; then
  printf '%s\n' "$out"
  exit 1
fi
printf '%s\n' "$out" | tail -n 3 | grep -E '^(Ran|OK)'
