# MASIE progress

## Completed

- Confirmed read, admin and push access to the public repository and default branch main.
- Preserved the original head commit 0088e1a02ce3be27dba58622c84b7329ecc28552 on remote branch backup-before-agent.
- Inspected the initial project and replaced its placeholder-only structure with the C++17 simulation engine, CLI, tests, documentation and CI.
- Added infrastructure dependencies, shocks, weighted service allocation and agent wellbeing/trust indicators.
- Added seeded per-tick infrastructure failure hazards and validation of risk parameters.
- Added conservation, microgrid capacity and accelerated-recovery interventions with strict target/window/intensity validation.
- Added CLI Monte Carlo replications, sequential 64-bit seeds, replication-aware CSV exports and final mean/sample-SD/percentile summaries.
- Added tools/analyze_results.py to calculate final-tick replication distributions using only the Python standard library.
- Added C++ tests for seeded repeatability, different-seed variation, shock behavior, policy effect and invalid input.
- Added Python analysis tests for final-tick selection, malformed input, same-number/different-seed isolation and summary CSV generation.
- Added validation for invalid enum values in agent service demands and infrastructure service assignments; included the required utility header explicitly in the CLI.
- Added a policy-matrix mode (`--policy all`) that runs all four built-in policies with the same replication seed sequence and writes one comparison CSV.
- Extended the experiment analyzer with paired policy-minus-`none` deltas using matching scenario/replication/seed identifiers, including paired means, sample SDs and percentile ranges.
- Updated model version to 0.2.0 and documented stochastic assumptions and policy parameters.

## Recent commits

- 41fafeff: feat: add stochastic infrastructure risk and resilience interventions
- 8423cac: feat: add seeded Monte Carlo experiments and policy evaluation
- 30f80f6: feat: add experiment analysis and Monte Carlo CLI checks
- 2e9a9c2: docs: document Monte Carlo experiments and resilience policies
- afc3d13: fix: validate service enums and preserve seed-level analytics
- cadc784: feat: add matched-seed resilience policy matrix experiments
- b61c6d5: fix: repair policy matrix CLI summary declaration
- f93b836: feat: calculate paired policy effects from matched Monte Carlo runs
- ad93e35: docs: record advanced experiment delivery and CI status
- 125d136: docs: correct final commit and current CI record
- 7aa4195: fix: restore policy matrix CLI summary declaration

## Validation status

- Previous release baseline: local clean Release build, 3/3 CTest, 3/3 Python launcher tests, syntax checks, scenario runs and installation check were reported passing.
- CI run 51503005260 for the corrected CLI commit 7aa4195 was queued at the last check; Ubuntu, Windows and macOS jobs had not started. Overall CI is pending, not green.
- A final source-tree review found the CLI summary declaration had regressed in a later tree update; commit 7aa4195 restores the declaration before relying on CI.
- CI includes C++ model tests, CLI smoke/invalid-input/Monte Carlo/policy-matrix tests, Python launcher and analytics tests, and Python syntax checks.
- The policy-matrix CLI path is included in CTest. The new paired policy-analysis behavior is covered by Python unit tests.

## Known environment limitations

- Native git clone cannot resolve github.com in the execution container; remote writes use the authenticated GitHub connection.
- Branch-protection metadata is not readable through the current integration (HTTP 403).
- A backup branch exists; backup-before-agent tag and a release tag remain unavailable because tag creation is not exposed.
- MASIE is a local CLI/research tool. No hosted deployment is configured or required.

## Next steps

- Verify the latest CI matrix on Linux, Windows and macOS and fix any failures.
- Create a release tag only after all checks pass and only if a supported tag operation is available.
