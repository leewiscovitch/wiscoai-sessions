#!/usr/bin/env bash
# Checks that the repo holds no value of any lab: no host or repo name of the owner's but this repo's own, no lab
# address. Why: the repo is public and shared by every project that adopts it; a lab's names belong in that lab's
# repo. The one name allowed is this repo's own path on GitHub, <owner>/wiscoai-sessions.
# Usage: tests/no_lab_values_test.sh (or ./test). Exit codes: 0 nothing found, 1 a hit (each one printed).
set -u
cd "$(dirname "$0")/.." || exit 1
# The two tests that hold these patterns themselves (patterns, not values) are left out
skip=$'tests/no_lab_values_test.sh\ntests/rules_test.sh'
# The allowed name is replaced before the second grep, so a line with both it and a lab value still fails
hits=$(git ls-files --cached --others --exclude-standard -z \
  | grep -zvxF "$skip" \
  | xargs -0 -r grep -nHE 'wisco|10\.42\.|192\.168\.' 2>/dev/null \
  | sed -E 's#[a-z]+wiscovitch/wiscoai-sessions|wiscoai-sessions#<this repo>#g' \
  | grep -E 'wisco|10\.42\.|192\.168\.')
if [ -n "$hits" ]; then
  printf '%s\n' "$hits" | sed 's/^/MISS: a lab value: /'
  exit 1
fi
echo "OK: no lab value"
