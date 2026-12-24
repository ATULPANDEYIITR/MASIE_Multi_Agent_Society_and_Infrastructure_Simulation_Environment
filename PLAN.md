# MASIE delivery plan

## Definition of done

- [x] Establish repository access and preserve the original commit on a remote backup branch.
- [x] Identify the existing project scope and baseline files.
- [x] Implement a documented C++17 agent-based simulation core for society and essential infrastructure.
- [x] Provide built-in baseline, growth, stress and recovery scenarios.
- [x] Validate model inputs, infrastructure dependencies, shocks and CLI arguments.
- [x] Produce deterministic per-tick metrics and a machine-readable CSV report.
- [x] Add automated C++ and Python tests for behavior, bounds, determinism and invalid inputs.
- [x] Provide a cross-platform launcher, CMake presets and CI on Linux, macOS and Windows.
- [x] Complete README, architecture, model assumptions, changelog, environment example and ignore rules.
- [x] Build from a clean directory and run all local tests.
- [x] Verify the committed GitHub tree, commit sequence and backup branch.
- [ ] Confirm all CI matrix jobs pass; create a release tag only if checks pass and a tag operation is available.

## Prioritized milestones

1. **Core model:** agents, service demand, infrastructure assets, dependencies, shocks and weighted allocation.
2. **User workflow:** CLI, built-in scenarios, CSV output and Python launcher.
3. **Quality:** validation, deterministic tests, warning-enabled builds and cross-platform CI.
4. **Documentation:** usage, assumptions, architecture, limitations and release notes.
5. **Delivery verification:** clean build, test results, remote commit and CI status.

## Decisions

- Keep the project focused on simulation; do not introduce an unrelated web frontend or external services.
- Use C++17 and the standard library so the model builds without package downloads.
- Keep the Python entry point as a launcher rather than maintaining a second simulation implementation.
- Treat modeled metrics as scenario estimates; document that they are not real-world forecasts or operational guidance.
