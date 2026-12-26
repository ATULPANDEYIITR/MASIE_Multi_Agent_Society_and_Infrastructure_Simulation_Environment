# MASIE progress

## Baseline and simulation engine

- Repository inspected before modification: C++17 simulation library and CLI, Python launcher and experiment analyzer, CMake build, C++/Python tests, CI, architecture and model assumption documentation.
- Existing history preserved, including remote branch backup-before-agent.
- Core simulation contains five aggregate agent groups, four infrastructure services, dependency-aware assets, deterministic shocks, seeded stochastic failures, conservation/microgrid/recovery policies, and matched-seed Monte Carlo policy evaluation.
- Latest pre-application hardening PR CI completed successfully on all six OS/Python combinations (Ubuntu, macOS, Windows; Python 3.10 and 3.13).

## Hardening changes

- Validated shock and intervention enum values and rejected duplicate infrastructure dependencies.
- Added finite aggregate population, demand, capacity and allocation-weight checks.
- Added runtime overflow guards for recovery, capacity, demand modifiers and aggregate metrics.
- Normalized allocation weights to avoid overflow when summing priorities.
- Hardened experiment CSV parsing against duplicate columns/rows, malformed data, invalid seed/tick/replication ranges and out-of-range or non-finite metrics.
- Corrected and tested quantile interpolation.

## MASIE Experiment Studio application

- Added an optional browser-based application while keeping the C++ engine as the simulation source of truth.
- Added a local Python HTTP API and responsive static dashboard with experiment configuration, background run status, service performance chart, policy comparison, persistent history and CSV download.
- Added strict run payload validation, one active experiment per app process, a 15-minute execution timeout, a 128 MiB CSV limit and dashboard-specific limits of 2,000 ticks and 250 replications.
- Added a versioned SQLite run catalog and startup recovery that marks interrupted runs as failed.
- Added loopback-only default binding, local Host and same-Origin validation for state-changing requests, restrictive browser security headers and no external frontend assets.
- Added multi-stage Dockerfile and Compose deployment: non-root runtime, read-only root filesystem, no-new-privileges, dropped capabilities, loopback-only host port publication and persistent named data volume.
- Added application API tests for validation, browser assets, local-origin controls, completed native simulation flow, SQLite history, policy-matrix analytics and CSV export.
- Bumped project/application release version to 0.3.0 and updated setup/deployment/security documentation.

## Current delivery status

- Previous hardening PR #1 remains the base for this continued application work; its six-job CI matrix passed. New application files and deployment work are being added on the same development branch for review in the updated PR.
- Application-specific Python and C++ tests and the container smoke job are included in the expanded workflow; their outcome must be read from the latest Actions run before release acceptance.
- No public cloud deployment or remote-user authentication is configured. The supplied deployment target is a trusted local workstation.
- No performance benchmark or manual cross-browser acceptance test has been claimed.
- No release tag has been created.

## Known limitations and follow-up

- The app intentionally runs one experiment at a time and does not yet support cancellation or multi-user access.
- Application history/exports are persisted locally. Users should back up the configured data directory or Docker volume.
- The browser UI has not been manually accepted in real desktop/mobile browsers from this execution environment.
- The simulation remains an illustrative research model and is not validated for live infrastructure operations.
