# Changelog

## v2.2.1

- Run checks record a source-tree fingerprint; editing product/test files makes old evidence fail `validate --final`.
- Requirements/invariants and check `covers` are validated in both directions.
- High-severity invariants require a behavioral check; implemented capabilities must link to active requirements.
- Reports fail on invalid/unverified ledgers instead of presenting a draft as final.
- Added `launch_smoke.py` for launching through the real user-facing entrypoint, probing HTTP, and cleaning up the process tree.
- Fixed `launch_smoke.py`: successful URLs no longer stay pending; Windows process cleanup uses process-group interruption.

## v2.2

- Added domain discovery, capability maps, change-impact records, invariants/state machines, ADRs, source-bound evidence and the final validation gate.
- Replaced form-only checking with executable `run-check` evidence and a human-readable report generated from the same ledger.
