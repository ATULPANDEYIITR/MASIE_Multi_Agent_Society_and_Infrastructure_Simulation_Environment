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
- Added strict run payload validation, one active experiment per app process, a 15-minute execution timeout, a 128 MiB CSV limit and dashboard-specific limits of 1,000 ticks and 100 replications.
- Added a versioned SQLite run catalog and startup recovery that marks interrupted runs as failed.
- Added loopback-only default binding, local Host and same-Origin validation for state-changing requests, restrictive browser security headers and no external frontend assets.
- Added multi-stage Dockerfile and Compose deployment: non-root runtime, read-only root filesystem, no-new-privileges, dropped capabilities, loopback-only host port publication and persistent named data volume.
- Added application API tests for validation, browser assets, local-origin controls, completed native simulation flow, SQLite history, policy-matrix analytics and CSV export.
- Bumped project/application release version to 0.3.0 and updated setup/deployment/security documentation.

## Current delivery status

- Previous hardening PR #1 remains the base for this continued application work; its six-job CI matrix passed. New application files and deployment work are being added on the same development branch for review in the updated PR.
- The first application CI run exposed one test-only failure: the invalid-scenario test asserted for a field name not included in the validator's supported-values error. The assertion now checks the actual contract. A new run is required to verify the correction.
- The workflow now checks browser JavaScript syntax with Node.js, compiles all Python application modules and test files, and includes a Docker end-to-end health/run/CSV smoke test.
- No public cloud deployment or remote-user authentication is configured. The supplied deployment target is a trusted local workstation.
- No performance benchmark or manual cross-browser acceptance test has been claimed.
- No release tag has been created.

## Known limitations and follow-up

- The app intentionally runs one experiment at a time and does not yet support cancellation or multi-user access.
- Application history/exports are persisted locally. Users should back up the configured data directory or Docker volume.
- A Playwright Chromium acceptance test now runs against the containerized app at desktop and mobile viewport sizes. It submits an all-policy experiment, validates rendered results and paired comparisons, and checks CSV download. This is automated browser acceptance, not a claim of manual physical-device testing.
- The simulation remains an illustrative research model and is not validated for live infrastructure operations.


## MASIE 0.4.0 follow-on branch

- Added reusable named experiment templates with validated settings and SQLite persistence.
- Added cancellation of queued/running experiments, native subprocess termination, a cancelled terminal state and a preserving SQLite migration.
- Added matched-seed comparisons between completed historical experiments.
- Added portable ZIP bundles with a versioned manifest and SHA-256 checksum for the original CSV.
- Added self-contained HTML reports with configuration, descriptive results, paired deltas and model caveats.
- Added application tests and expanded Playwright desktop/mobile browser acceptance for templates, comparisons and research exports.
- This 0.4.0 work is on branch agent/masie-next-five-developments-2026-12-26 and is not merged into main.


## MASIE 0.5.0 research workspace branch

- Added schema-v4 run annotations: labels, normalized tags, research notes, pinned state, updated timestamp and source-run lineage.
- Added searchable and paginated run history with parameterized scenario, policy, status, text and pinned filters; pinned runs sort first.
- Added configuration-preserving reruns with explicit parent-run provenance.
- Added a multi-run completed-history ZIP archive with per-file SHA-256 checksums and size/count limits.
- Added deterministic percentile-bootstrap intervals to matched-run comparisons, with clear descriptive-only interpretation limits.
- Added automated API and Chromium browser coverage for annotations, filters, archive downloads, rerun lineage and mobile layout.
- This work is on branch agent/masie-v05-research-workspace-2026-12-27 and is stacked on the unmerged 0.4.0 development branch.
