# Architecture

MASIE is a seeded, discrete-time agent-based experiment environment with a C++17 simulation core, Python analysis tools, and an optional browser-based local application. The simulator and application use the C++ and Python standard libraries plus CMake; the local app uses Python's built-in HTTP server and SQLite modules. No external runtime package or third-party web framework is required.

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
| masie_app/service.py | Run validation, bounded experiment worker, SQLite catalog, export and summary lifecycle |
| masie_app/server.py | Local HTTP API, same-origin checks, security headers and static application hosting |
| web/ | Responsive browser UI, charts, experiment history and export controls |
| app.py | Build-if-needed launcher for the local browser application |
| tests/ | C++ model, Python launcher, analysis and application API tests |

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


## Browser application architecture

The optional MASIE Experiment Studio keeps the C++ executable as the authoritative simulation engine. The browser sends a strict JSON experiment request to the local Python HTTP service. The service validates an allow-list of scenario/policy names, integer ranges and the 64-bit seed sequence, then invokes the native executable with an argument array (no shell) and a generated CSV destination.

A single background worker runs at a time to keep CPU and disk use predictable. The service tracks queued/running/completed/failed state in SQLite, validates the produced CSV through the shared analysis module, stores summary statistics, and exposes the original CSV through a run-specific download endpoint. The database uses SQLite transaction support and a schema version; incomplete runs are marked failed on the next startup.

The browser is a static same-origin application with no CDN assets or external JavaScript dependencies. It displays final-tick distributions and a compact mean-performance chart. The dashboard is intentionally local and does not implement remote accounts, multi-user authorization, or a public API.

## Local deployment architecture

A native launch (python app.py) builds the C++ executable using the repository's existing CMake launcher and binds the HTTP server to 127.0.0.1 by default. The optional container image uses a multi-stage build, runs as an unprivileged user, and stores persistent application data under /data. The supplied Compose configuration publishes the port only on the host loopback address and applies a read-only container root filesystem, dropped Linux capabilities, and no-new-privileges.


## Experiment templates and run cancellation

Named templates persist only validated experiment settings in SQLite and can be updated by case-insensitive name. They do not modify existing runs. The local worker maintains a per-run cancellation request and, for native runs, a subprocess handle so an active simulation can be terminated. Cancelled runs use a dedicated database terminal state and do not expose result exports.

## Historical comparisons

The comparison endpoint accepts two completed individual-policy runs only when scenario, tick count, replication count and base seed match. It validates each CSV through the shared analyzer, identifies the final observation by replication and seed, and calculates paired candidate-minus-reference metric differences. Missing or mismatched pairs cause a validation error rather than an incomplete comparison.

## Research exports

The ZIP bundle contains a versioned manifest, summary JSON and original CSV. The manifest stores application and run provenance together with a SHA-256 checksum and byte count for the CSV. A separate self-contained HTML report includes run configuration, descriptive distributions and paired policy deltas and includes interpretation limits.


## Research workspace and catalog schema 4

The SQLite run record stores an optional display label, normalized tag list, research notes, a pinned flag, source-run lineage and the latest metadata update time. Existing run history is preserved during the schema 3 to 4 migration. The local API supports parameterized scenario/policy/status/pinned/search filters and offset pagination; user-supplied values are always SQL parameters rather than interpolated SQL fragments.

A rerun creates a new experiment record and preserves the source run ID without changing the scenario, policy, tick count, replication count or base seed. A completed-history archive contains per-run original CSV and summary files, with file sizes and SHA-256 digests in its manifest. The archive is bounded by a maximum run count and uncompressed byte size.

Matched historical comparisons additionally compute a deterministic percentile-bootstrap interval from the paired per-replication deltas. The interval describes resampling variability within the chosen simulation outputs. It does not calibrate the model or establish real-world causal effects.
