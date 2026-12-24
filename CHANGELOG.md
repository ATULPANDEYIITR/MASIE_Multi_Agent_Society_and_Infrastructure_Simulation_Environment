# Changelog

All notable changes to MASIE are documented here.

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
