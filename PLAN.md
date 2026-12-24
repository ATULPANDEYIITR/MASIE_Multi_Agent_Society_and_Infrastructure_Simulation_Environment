# MASIE delivery plan

## Definition of done

- [x] Preserve the original repository state on a remote backup branch.
- [x] Implement a documented C++17 agent-based simulation core for society and essential infrastructure.
- [x] Provide baseline, growth, stress and recovery scenarios.
- [x] Validate agents, infrastructure dependencies, shocks, failure risks, interventions and CLI inputs.
- [x] Produce per-tick metrics and traceable CSV experiment exports.
- [x] Add seeded stochastic infrastructure failures with reproducible runs.
- [x] Add conservation, microgrid capacity and recovery interventions.
- [x] Add bounded Monte Carlo replications and final distribution summaries.
- [x] Add an all-policy experiment matrix using matched replication seeds.
- [x] Add paired policy-effect statistics against the no-intervention control.
- [x] Add Python standard-library analysis of replication output.
- [x] Add C++ and Python tests for model behavior, determinism, policy effects and analysis output.
- [x] Provide a Python launcher, CMake presets, installation rules and cross-platform CI.
- [x] Complete README, architecture, model assumptions, changelog, environment example and ignore rules.
- [x] Verify the final GitHub tree and backup branch.
- [ ] Confirm the latest Linux, Windows and macOS CI matrix passes.
- [ ] Create a release tag only if all checks pass and the GitHub connection supports tag creation.

## Prioritized milestones

1. **Simulation core:** agents, services, infrastructure, dependencies, shocks and allocation.
2. **Advanced risk:** seeded stochastic failure hazards and replayable runs.
3. **Policy experiments:** conservation, capacity boosts and recovery interventions.
4. **Experiment analytics:** Monte Carlo replications, CSV provenance and uncertainty summaries.
5. **Quality and documentation:** unit/integration tests, cross-platform CI and model limitations.
6. **Delivery verification:** clean build and passing matrix CI.

## Decisions

- Keep the project focused on agent-based simulation and infrastructure resilience.
- Use C++17 and the standard library; avoid unnecessary service costs and external dependencies.
- Keep Python as the launcher and analysis layer, with the simulation source of truth in C++.
- Treat results as assumption-driven research experiments, not real-world forecasts or operational recommendations.
