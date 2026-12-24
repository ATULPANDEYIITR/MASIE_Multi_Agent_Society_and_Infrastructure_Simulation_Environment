# Architecture

MASIE is a deterministic, discrete-time agent-based simulation with a small C++17 core and a Python build launcher. It uses only the C++ standard library and CMake; no network service or external runtime package is required.

## Runtime flow

1. The CLI validates scenario, tick count and output options.
2. ScenarioFactory creates one of the versioned built-in scenario definitions.
3. Simulation validates agent groups, infrastructure assets, shock targets and the infrastructure dependency graph.
4. Each tick recovers asset health, applies active shocks, resolves dependency-adjusted service capacity and computes demand.
5. A weighted max-min allocator distributes each service to agent groups without exceeding group demand or available capacity.
6. Population-weighted wellbeing and trust indicators are updated and a TickMetric snapshot is recorded.
7. The CLI prints a final summary and optionally writes the full time series to CSV.

## Core modules

| Module | Responsibility |
| --- | --- |
| include/masie/simulation.hpp | Public model types and simulation interface |
| src/simulation.cpp | Validation, scenario definitions, dependency resolution, shocks, allocation and metric updates |
| src/main.cpp | CLI parsing, report generation and user-facing errors |
| main.py | Cross-platform CMake build-and-run wrapper |
| tests/ | C++ model tests and Python launcher tests |

## Dependency model

Infrastructure assets may depend on other assets. The constructor validates every dependency and computes a topological order. Cycles and unresolved references fail fast. An asset's usable capacity is its nameplate capacity multiplied by health, reliability, the product of its dependency factors and any active outage factor.

## Allocation model

For each service, each agent group's demand is population multiplied by per-capita demand and any active demand-surge multiplier. Allocation weights combine priority, vulnerability and resilience. Weighted max-min allocation fills small requests first and redistributes remaining capacity, so no group receives more than its demand and total allocation cannot exceed service capacity.

## Determinism and state

The model contains no random sampling or wall-clock inputs. Identical scenario definitions and tick counts produce identical time series. Each call to run resets agent and asset state to the scenario's initial values.

## Extension points

New scenarios should be added to ScenarioFactory with explicit model assumptions and tests. New services require updating the Service enum, service_count, all_services, serialization and tests together. New shock types must be validated before being applied in the tick loop.
