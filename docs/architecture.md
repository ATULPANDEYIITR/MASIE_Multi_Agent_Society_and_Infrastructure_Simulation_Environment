# Architecture

MASIE is a seeded, discrete-time agent-based experiment environment with a C++17 simulation core and Python analysis tools. It uses the C++ and Python standard libraries plus CMake. No network service or external runtime package is required.

## Runtime flow

1. The CLI validates scenario, policy, tick count, replication count, seed and output options.
2. ScenarioFactory creates the selected built-in scenario and adds the requested validated interventions.
3. Simulation validates agent groups, asset risks, shocks, interventions and the infrastructure dependency graph.
4. Each tick applies asset recovery, scheduled shocks and seeded random failures, then resolves dependency-adjusted service capacity.
5. Active interventions modify service demand, capacity or recovery rates.
6. A weighted max-min allocator distributes each service across agent groups without exceeding group demand or available capacity.
7. Population-weighted wellbeing and trust indicators are updated and a TickMetric snapshot is recorded.
8. The experiment runner executes consecutive seeds for each selected policy, enabling matched-seed policy comparisons, aggregates the final tick and exports a policy-labelled CSV file.
9. The Python analysis utility selects the final tick per seed/replication and calculates descriptive distributions plus paired policy deltas against the no-intervention control when matched runs are present.

## Core modules

| Module | Responsibility |
| --- | --- |
| include/masie/simulation.hpp | Public model types, shocks, interventions and simulation interface |
| src/simulation.cpp | Scenario definitions, validation, stochastic failure, dependency resolution, interventions, allocation and metric updates |
| src/main.cpp | CLI parsing, Monte Carlo orchestration, uncertainty summaries and CSV generation |
| main.py | Cross-platform CMake build-and-run wrapper |
| tools/analyze_results.py | Standard-library experiment CSV analysis |
| tests/ | C++ model, Python launcher and analysis tests |

## Dependency model

Infrastructure assets may depend on other assets. The constructor validates every dependency and computes a topological order. Cycles and unresolved references fail fast. An asset's usable capacity is its nameplate capacity multiplied by health, reliability, the product of its dependency factors and any active outage factor, then adjusted by active capacity-boost interventions.

## Stochastic failure model

Each asset has a per-tick failure probability and a failure severity. Each tick, a Bernoulli event is sampled using the simulation's std::mt19937_64 engine. On failure, health is multiplied by one minus the severity adjusted by resilience. Asset recovery is applied before new scheduled shock damage and stochastic failure for that tick.

The stress scenario defines illustrative failure probabilities for its grid, water-treatment and mobility assets. Those values are visible in the scenario factory rather than hidden in a calibration layer.

## Intervention model

A scenario can contain time-bounded actions:

- DemandReduction applies a multiplicative demand reduction to one service.
- CapacityBoost increases one asset's available capacity without changing its nameplate value.
- RecoveryBoost temporarily multiplies an asset's recovery rate.

The built-in policy presets are none, conservation, microgrid and combined. All intervention identifiers, targets, tick windows and intensities are validated before a run.

## Allocation model

For each service, each agent group's demand is population multiplied by per-capita demand and the active shock/intervention demand multiplier. Allocation weights combine priority, vulnerability and resilience. Weighted max-min allocation fills smaller requests first and redistributes remaining capacity, so no group receives more than its demand and total allocation cannot exceed service capacity.

## Monte Carlo experiments

The random engine is initialized with an explicit 64-bit seed. Each call to run resets agent and asset state and reseeds the engine. Identical scenario definitions, model versions, seeds and compatible runtime implementations reproduce the same trajectories. The CLI runs consecutive seeds from the supplied base seed and reports final-tick mean, sample standard deviation and interpolated 5th, 50th and 95th percentiles.

When a policy-matrix CSV contains the no-intervention policy and matching replication/seed identifiers, the analyzer calculates paired differences for each metric (policy minus none). This uses the common seed sequence as a matched experiment design. Missing control matches are excluded from the paired comparison count.

The uncertainty summary is descriptive. It is not a calibrated statistical confidence interval for a real population or infrastructure system.

## Extension points

Add scenarios in ScenarioFactory with explicit assumptions and tests. Compose new policy presets from validated intervention records. New services require updating Service, service_count, all_services, serialization and tests together. New shock and intervention types must be validated before use in the tick loop.


## Input validation and numerical invariants

The public Scenario constructor validates non-empty and unique identifiers, supported service/shock/intervention enum values, finite agent and asset parameters, unique infrastructure dependencies, valid references, and an acyclic dependency graph. It also checks that derived allocation weights and aggregated population, demand and capacity remain finite. Duplicate dependency edges are rejected instead of silently multiplying a dependency factor.

The tick loop checks derived recovery, capacity, demand modifiers and aggregate metrics for floating-point overflow. Fair-allocation weights are normalized by the largest active weight before summation, preserving relative priorities while avoiding overflow in the weight total.

The Python experiment analyzer validates the CSV schema, rejects duplicate columns and duplicate scenario/policy/replication/seed/tick observations, enforces the CLI's replication and tick bounds and the unsigned 64-bit seed range, and checks every modeled proportion for finiteness and the [0, 1] range. It reads rows incrementally and retains only final observations keyed by replication identity.
