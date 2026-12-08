#!/usr/bin/env bash
# Tests bin/lanex-launch: the first call fetches, checks and runs; the second does not fetch; a changed file fails
# the checksum (exit 3, nothing installed); no network and an older binary: it runs, stderr says `not fetched`.
# Usage: tests/launch_test.sh (or ./test). Exit codes: 0 all hold, 1 a miss (each one printed).
# Why: the launcher is what hosts run once lanex is a release binary; it must never run an unchecked file.
set -u
cd "$(dirname "$0")/.." || exit 1
launch=$PWD/bin/lanex-launch
fail=0
miss() { echo "MISS: $*"; fail=1; }
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
os=$(uname -s | tr '[:upper:]' '[:lower:]')
case $(uname -m) in x86_64) arch=amd64 ;; aarch64 | arm64) arch=arm64 ;; *) arch=$(uname -m) ;; esac
name=lanex-$os-$arch
mkdir -p "$tmp/rel/v1.0.0" "$tmp/src" "$tmp/home"
printf '#!/bin/sh\necho "fake 1.0.0: $*"\n' > "$tmp/rel/v1.0.0/$name"
echo 1.0.0 > "$tmp/src/version"
(cd "$tmp/rel/v1.0.0" && sha256sum "$name") > "$tmp/src/checksums"
export LANEX_HOME=$tmp/home LANEX_RELEASE_URL=file://$tmp/rel LANEX_LAUNCH_DIR=$tmp/src

out=$("$launch" a b 2>&1); rc=$?
[ "$rc" -eq 0 ] && [ "$out" = "fake 1.0.0: a b" ] || miss "first call: rc=$rc out=$out"
rm -rf "$tmp/rel"
out=$("$launch" c 2>&1); rc=$?
[ "$rc" -eq 0 ] && [ "$out" = "fake 1.0.0: c" ] || miss "second call fetched or failed: rc=$rc out=$out"

# a changed file: exit 3, nothing installed
mkdir -p "$tmp/rel/v1.1.0"
printf '#!/bin/sh\necho evil\n' > "$tmp/rel/v1.1.0/$name"
echo 1.1.0 > "$tmp/src/version"
(cd "$tmp/src" && printf '%s  %s\n' "$(printf 'something else' | sha256sum | cut -d' ' -f1)" "$name" > checksums)
out=$("$launch" 2>&1); rc=$?
[ "$rc" -eq 3 ] || miss "bad checksum: rc=$rc out=$out"
[ ! -e "$tmp/home/bin/lanex-1.1.0" ] || miss "bad checksum: a file was installed"
case $out in *evil*) miss "bad checksum: the file ran" ;; esac

# the URL gone, version raised: the older one runs
rm -rf "$tmp/rel"
out=$("$launch" d 2>&1); rc=$?
[ "$rc" -eq 0 ] || miss "no network: rc=$rc out=$out"
case $out in *"fake 1.0.0: d"*) ;; *) miss "no network: the old binary did not run: $out" ;; esac
case $out in *"not fetched"*) ;; *) miss "no network: stderr lacks 'not fetched': $out" ;; esac

# nothing there at all: exit 1
rm -rf "$tmp/home/bin"
out=$("$launch" 2>&1); rc=$?
[ "$rc" -eq 1 ] || miss "nothing at all: rc=$rc out=$out"
exit "$fail"
