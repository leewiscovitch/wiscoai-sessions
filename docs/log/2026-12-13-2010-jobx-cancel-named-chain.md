# 2026-12-13 · lane jobx-cancel · `jobx cancel <chain>` closes only the named chain

Model: sonnet. The owner's yes: "both/approved". Found by lane approvals: `jobx cancel proof --lane approvals` run twice; the second closed the running `proof-broken`.

## Done

- `lanex-chain cancel --chain <name>`: refuses (exit 1, nothing closed) when the lane's record is another chain. Without `--chain` it works as before
- `jobx cancel <chain>` always passes `--chain`; when the lane's chain is another one it says so, writes no approvals line and exits 1 if it cancelled no job either
- Tests: `tests/lanex_chain_test.sh` (wrong chain refused, record kept; right chain closes), `tests/jobx_test.py` (the case as found; the plain cancel keeps working with `--chain`)
- Usage text in `bin/jobx` and `bin/lanex-chain`; no other doc describes these commands

**Not live:** the installed `jobx` comes from the lab's role `jobx`; that role must be run for this to take effect (the coordinator asks the owner).

Next: nothing planned.
