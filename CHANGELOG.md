# Changelog

All notable changes to MASIE are documented here.

## [0.5.0] - 2026-12-27

### Added

- Editable run labels, up to eight normalized tags, research notes and pinned-run status in the local SQLite catalog.
- Searchable history with scenario, policy, status and pinned filters, stable pagination and pinned-first ordering.
- One-click reruns that copy the original configuration and record source-run lineage.
- Multi-run completed-history ZIP archives with manifest metadata and SHA-256 checksums for every CSV and summary.
- Deterministic percentile-bootstrap intervals for matched candidate-minus-reference mean deltas, with explicit interpretation caveats.
- API, persistence, provenance, and Chromium desktop/mobile tests for the new research-workspace features.

### Changed

- Bumped CMake and application version to 0.5.0.
- Extended the SQLite catalog to schema version 4 with a preserving metadata and run-lineage migration.
- Updated browser history controls, annotation editor, archive export and comparison presentation.


## [0.4.0] - 2026-12-26

### Added

- Named experiment templates with validated save, update, load and delete operations.
- Cancellation of queued/running simulations, native subprocess termination and a dedicated cancelled database state.
- Historical experiment comparison using matched replication seeds and paired policy deltas.
- Portable ZIP bundles with manifest, summary, original CSV and SHA-256 checksum.
- Self-contained HTML research reports with run provenance, descriptive results, paired effects and caveats.
- Expanded API unit tests and Chromium desktop/mobile browser acceptance for the new workflows and exports.

### Changed

- Bumped CMake and application version to 0.4.0.
- Extended SQLite migrations to schema version 3.

## [0.3.0] - 2026-12-26

### Added

- Browser-based MASIE Experiment Studio for configuring and monitoring local experiments.
- Local JSON API with validated scenario, policy, tick, replication and seed constraints.
- Single-worker asynchronous experiment execution through the existing C++ simulator.
- SQLite run catalog with restart recovery for interrupted runs.
- Dashboard metrics, policy selection, responsive service chart, history view and CSV downloads.
- Same-origin checks, loopback-only default binding, security headers and bounded request/run/export limits.
- Multi-stage Docker image and loopback-only Docker Compose deployment with a non-root runtime, read-only root filesystem, dropped capabilities and persistent data volume.
- Application API tests covering validation, persistence, experiment completion, policy matrix output, CSV downloads and local-origin security.
- Dedicated user and deployment guides for native installation, Docker Compose, experiment interpretation, history, backups and troubleshooting.
- Headless Chromium desktop/mobile browser acceptance for experiment submission, summary rendering, paired policy metrics and CSV download.

### Changed

- Bumped project/application version to 0.3.0.
- Documented the optional browser app, local deployment and Docker Compose workflow.

## [0.2.1] - 2026-12-26

### Added

- Strict shock and intervention enum validation and duplicate infrastructure dependency rejection.
- Finite aggregate demand, capacity, population and allocation-weight validation.
- Runtime overflow guards for recovery, capacity and demand modifier calculations.
- Scale-normalized weighted allocation to avoid overflow in aggregate priority weights.
- Strict experiment CSV validation for duplicate observations, malformed fields, identifier ranges and bounded finite metrics.
- Regression tests for invalid enums, duplicate dependencies, arithmetic overflow and malformed experiment data.
- CI coverage for Python 3.10 and 3.13 across Linux, macOS and Windows.
- Security boundary and safe-use documentation.

### Changed

- Documented Python 3.10 as the supported minimum version.

## [0.2.0] - 2026-12-24

### Added

- Seeded stochastic infrastructure failure hazards with replayable random seeds.
- Time-bounded conservation, microgrid capacity and accelerated-recovery interventions.
- Monte Carlo CLI controls for up to 1000 replications and 64-bit base seeds.
- Final-run means, sample standard deviations and 5th/50th/95th percentile summaries.
- Replication-aware CSV export with scenario, policy and seed provenance.
- All-policy matrix execution using matched random seeds across intervention presets.
- Paired policy-minus-control effect summaries using common seed/replication identifiers.
- Python standard-library utility for final-tick experiment analysis.
- Expanded C++ and Python tests for stochastic repeatability, policy effects and experiment statistics.

### Changed

- Updated model version to 0.2.0 and documented stochastic and intervention assumptions.

## [0.1.0] - 2026-12-24

### Added

- C++17 agent-based simulation of population groups and essential infrastructure services.
- Baseline, growth, compound stress and recovery scenarios.
- Infrastructure dependency validation, deterministic capacity shocks and demand surges.
- Weighted max-min service allocation with bounded wellbeing, trust and service metrics.
- CLI summaries, per-tick CSV output and a cross-platform Python build launcher.
- C++ and Python automated tests, CMake presets, multi-platform GitHub Actions CI and model documentation.
