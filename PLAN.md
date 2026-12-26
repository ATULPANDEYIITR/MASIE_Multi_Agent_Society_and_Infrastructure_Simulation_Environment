# MASIE delivery plan

## Definition of done

- [x] Preserve the original repository state on a remote backup branch.
- [x] Implement the C++17 agent-based simulation core and four documented scenarios.
- [x] Implement infrastructure dependencies, deterministic shocks, stochastic failures and resilience interventions.
- [x] Implement bounded Monte Carlo experiments, matched-seed policy matrices and paired policy analytics.
- [x] Validate simulation inputs, enum values, dependency graphs and finite numerical operations.
- [x] Validate experiment CSV schema, observations, identifiers and metric ranges.
- [x] Provide C++ and Python regression coverage.
- [x] Provide a Python launcher, CMake presets, installation rules and cross-platform CI.
- [x] Build MASIE Experiment Studio with a local browser UI, experiment builder, asynchronous single-run execution, SQLite history, summaries, charts and CSV downloads.
- [x] Restrict the native application server to loopback by default and add same-origin request checks, bounded request/run/export limits and browser security headers.
- [x] Provide a multi-stage Docker image and Docker Compose deployment using a non-root runtime, read-only container filesystem, dropped capabilities, no-new-privileges and a persistent data volume.
- [x] Update README, architecture, security, deployment and changelog documentation.
- [ ] Pass the expanded six-platform Python matrix and Docker application smoke test for the application release.
- [ ] Perform manual browser acceptance testing on a desktop and mobile browser before calling the UI release fully accepted.
- [ ] Publish a release tag only after the final CI and manual acceptance gates pass, if supported.

## Release validation gates

1. **Simulation:** C++ build, six CTest cases, scenario smoke tests and CLI policy-matrix test.
2. **Python:** app, launcher and analytics unit tests on Python 3.10 and 3.13 across Linux, macOS and Windows.
3. **Application API:** request validation, local-origin enforcement, persistence, single-run concurrency, interrupted-run recovery, CSV export and policy-matrix summaries.
4. **Container:** reproducible Docker build, container health endpoint, one completed native simulation and CSV download.
5. **User acceptance:** verify layout and interaction in current desktop/mobile browsers, including resizing and keyboard navigation.

## Architecture decisions

- Keep C++17 as the single source of truth for simulation behavior.
- Use Python standard-library modules for the optional local HTTP service, orchestration, SQLite history and CSV analysis.
- Avoid third-party Python and JavaScript runtime dependencies.
- Keep the browser application local-only; do not expose it as an unauthenticated public service.
- Retain the native CLI's higher limits. Apply stricter limits in the interactive app to reduce accidental resource exhaustion.
- Treat every model result as assumption-driven research output, not a calibrated forecast or operational recommendation.
