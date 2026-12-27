# MASIE | Multi-Agent Society and Infrastructure Simulation Environment

**A reproducible agent-based experiment environment for studying how society-level demand, infrastructure capacity, interdependencies, random failures and resilience policies interact.**

MASIE models aggregated community and economic groups as agents, essential-service infrastructure as capacity-bearing assets, and disruptions as explicit scenario events. It reports service availability, population-weighted wellbeing and social trust across discrete simulation ticks.

> **Scope:** MASIE is a research and learning prototype. Its scenario outputs are not calibrated forecasts, emergency-response guidance or operational decisions.

## What it does

- Models five representative agent groups: households, high-vulnerability communities, local commerce, light industry and public services.
- Simulates electricity, water, mobility and healthcare demand.
- Models infrastructure reliability, asset health, recovery, dependencies and per-tick random failure hazards.
- Applies deterministic disruptions, stochastic asset degradation and temporary demand surges.
- Evaluates conservation, microgrid-capacity and accelerated-recovery interventions.
- Runs seeded Monte Carlo replications and reports means, sample standard deviations and percentile ranges.
- Allocates constrained services with weighted max-min fairness.
- Tracks service levels, wellbeing and trust at every tick.
- Exports replication-aware CSV time series and includes a Python experiment-analysis utility.
- Includes MASIE Experiment Studio with named templates, cancellable runs, matched historical comparisons and bootstrap intervals, annotated/pinned experiments, searchable paginated history, linked reruns, verified single-run and multi-run ZIP archives, and standalone HTML reports.
- Builds on C++17 and the Python standard library, with CMake and Docker Compose deployment.

## Scenario gallery

| Scenario | What it explores |
| --- | --- |
| baseline | A balanced regional system with essential services and moderate capacity constraints. |
| growth | 18% population growth against unchanged infrastructure capacity. |
| stress | Electricity and water disruptions, an electricity demand surge and stochastic asset failure hazards. |
| recovery | A mobility disruption followed by resilient asset recovery and service restoration. |

Random failures are controlled by a 64-bit seed. A run is reproducible with the same scenario, model version, seed and compatible C++ runtime. Baseline, growth and recovery have no random failure hazards by default; stress includes seeded stochastic failures.

## Quick start

### Requirements

- CMake 3.20 or newer
- A C++17 compiler (GCC 10+, Clang 12+ or a current MSVC toolchain recommended)
- Python 3.10+ for the convenience launcher, tests and experiment-analysis utility

No third-party C++ or Python packages are required. The simulator and CLI do not need API keys, credentials, a database or network access. The optional browser app uses Python's built-in HTTP server and SQLite modules for local experiment history.

### Build with CMake

    cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
    cmake --build build --config Release --parallel

Run a baseline simulation:

    ./build/masie --scenario baseline --ticks 30

On Windows, the executable is typically build/Release/masie.exe when using a multi-configuration generator.

### Run through Python

    python main.py --scenario stress --ticks 40 --replications 100 --seed 2026 --output results/stress.csv

To use a custom build directory:

    python main.py --build-dir build/debug --config Debug --scenario recovery --ticks 25

### Launch the browser application

MASIE Experiment Studio provides a browser interface for configuring runs, tracking completion, reviewing descriptive metrics and retrieving the original CSV export. It builds the native simulator automatically the first time it starts:

    python app.py

Open http://127.0.0.1:8765 in your browser. Use --build-dir, --config, --data-dir and --port to customize the local setup:

    python app.py --build-dir build --config Release --data-dir data --port 8765

The app stores its SQLite catalog and CSV exports in data/ by default. It runs one experiment at a time and applies application limits of 1,000 ticks and 100 replications per request. The native CLI retains its separate limits of 10,000 ticks and 1,000 replications. The [user guide](docs/user-guide.md) explains configuration, scenarios, metrics, policy comparisons and CSV exports; the [deployment guide](docs/deployment.md) covers native and Docker installation.

### Run a policy experiment

    python main.py --scenario stress --policy combined --ticks 40 --replications 250 --seed 2026 --output results/stress-combined.csv

Run all built-in policies with the same seed sequence:

    python main.py --scenario stress --policy all --ticks 40 --replications 250 --seed 2026 --output results/stress-policy-matrix.csv

Available policies:

| Policy | Effect |
| --- | --- |
| none | No intervention. |
| conservation | Reduces electricity demand by 12% and water demand by 8% during the intervention window. |
| microgrid | Boosts modeled solar and water-reserve capacity and accelerates grid recovery. |
| combined | Applies both conservation and microgrid interventions. |
| all | Runs all four policies in one CSV experiment using identical replication seed sequences. |

Policy effects are illustrative what-if assumptions, not empirically established intervention impacts.

### Analyze experiment output

    python tools/analyze_results.py results/stress-combined.csv --output results/stress-summary.csv

The analysis utility selects the final available tick for each seed/replication and produces mean, sample standard deviation, 5th percentile, median and 95th percentile for each system metric. For policy-matrix files, it also calculates paired policy-minus-control deltas against the `none` policy for matching seeds.

### Install the native executable and development library

    cmake --install build --prefix ./install

### CMake presets

    cmake --preset release
    cmake --build --preset release
    ctest --preset release

A debug preset is also available. Ninja must be installed to use presets; direct CMake commands work with the generator selected by CMake.

## Command-line reference

    masie [options]

    --scenario NAME      baseline | growth | stress | recovery (default: baseline)
    --policy NAME        none | conservation | microgrid | combined | all (default: none)
    --ticks N            Number of ticks, 1..10000 (default: 30)
    --replications N     Monte Carlo runs, 1..1000 (default: 1)
    --seed N             Base unsigned 64-bit random seed (default: 42)
    --output PATH        CSV experiment output path
    --no-csv             Do not write a CSV file
    --quiet              Print only the final summary
    --help               Show command help

The seed for replication i is the base seed plus i - 1. MASIE validates the seed range to prevent overflow. The default output is results/masie-results.csv; each row is identified by scenario, policy, replication, seed and tick. Policy-matrix mode runs the four policies against the same base scenario and matched seed sequence, helping isolate policy differences from changes in random draws.

## Understanding the output

Each CSV row represents one tick of one replication and includes scenario, policy, replication, seed, tick, social metrics, aggregate demand and service-specific availability. The terminal summary reports final-tick means, sample standard deviations and 5th-95th percentile ranges across replications. These are distributions of model outputs under the chosen assumptions, not real-world confidence intervals.

A service level of 1.0 means all modeled demand was met for that tick. It does not imply that an actual region is resilient or risk-free.

## Model overview

Agent groups have population, per-capita demand, priority, vulnerability, resilience, wellbeing and trust. Infrastructure assets have capacity, reliability, health, resilience, recovery rate, per-tick failure probability, failure severity and optional dependencies. A shock reduces an asset's capacity or increases demand for a service. An intervention reduces demand, boosts asset capacity or accelerates asset recovery.

For each tick, MASIE applies recovery, scheduled shocks and seeded stochastic asset failures, computes dependency-adjusted capacity, applies active interventions, calculates group demand and distributes available capacity. Allocation weights account for priority, vulnerability and resilience. Group wellbeing and trust are updated from service satisfaction, then aggregate metrics are recorded.

Read docs/architecture.md and docs/model-assumptions.md before interpreting results.

## Configuration

The current release uses four built-in scenarios and four intervention presets. No .env file is required. .env.example documents that there are no credentials or secrets. Extend ScenarioFactory in src/simulation.cpp to add scenarios or policy presets, with explicit assumptions and tests.

Monte Carlo runs are limited to 1000 replications and 10000 ticks per replication. The CLI is designed for bounded local experiments.

## Tests and quality checks

    cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DMASIE_BUILD_TESTS=ON
    cmake --build build --config Release --parallel
    ctest --test-dir build -C Release --output-on-failure
    python -m unittest discover -s tests -p "test_*.py" -v
    python -m py_compile app.py main.py masie_app/__init__.py masie_app/service.py masie_app/server.py tests/test_app.py tests/test_launcher.py tests/test_analysis.py tools/analyze_results.py

The suite covers model bounds, enum and dependency validation, finite aggregate arithmetic, seeded stochastic repeatability, policy effects, CLI Monte Carlo and policy-matrix execution, paired policy-effect analytics, malformed and duplicate CSV observations, metric bounds, identifier ranges, Python binary discovery, local HTTP security checks, template persistence, cancellation, matched comparisons and deterministic bootstrap intervals, run annotations, pinned/searchable/paginated history, rerun lineage, single-run bundle checksums, multi-run archive checksums and standalone HTML reports. The Docker CI job exercises the browser in headless Chromium at desktop and mobile viewports, saves and loads a template, runs policy experiments, verifies matched comparisons and downloads CSV, ZIP and HTML exports. GitHub Actions runs on Linux, macOS and Windows with Python 3.10 and 3.13.

## Repository layout

    .
    ├── .github/workflows/ci.yml
    ├── masie_app/
    │   ├── server.py
    │   └── service.py
    ├── web/
    │   ├── index.html
    │   ├── app.js
    │   └── styles.css
    ├── docs/
    │   ├── architecture.md
    │   ├── deployment.md
    │   ├── model-assumptions.md
    │   ├── security.md
    │   └── user-guide.md
    ├── include/masie/simulation.hpp
    ├── src/
    │   ├── main.cpp
    │   └── simulation.cpp
    ├── tests/
    │   ├── test_analysis.py
    │   ├── test_app.py
    │   ├── test_launcher.py
    │   └── test_simulation.cpp
    ├── tools/
    │   └── analyze_results.py
    ├── CMakeLists.txt
    ├── CMakePresets.json
    ├── CHANGELOG.md
    ├── PLAN.md
    ├── PROGRESS.md
    ├── app.py
    ├── main.py
    ├── Dockerfile
    ├── docker-compose.yml
    └── README.md

## Deployment

MASIE is a local research application, not a hosted multi-user service. For a native installation, run python app.py; it builds the C++ simulator and starts the local browser app on 127.0.0.1:8765. SQLite history and CSV exports remain in the selected data directory.

#### Docker Compose deployment

Docker is optional. From the repository root:

    docker compose up --build -d
    docker compose ps
    docker compose logs -f masie

Open http://127.0.0.1:8765. The Compose file publishes the service only on the host loopback interface, runs the container as a non-root user, drops Linux capabilities, enables a read-only container root filesystem, and persists application data in the masie-data volume.

Stop the app without deleting saved experiments:

    docker compose down

To delete the saved local history and exports as well, explicitly remove the named volume:

    docker compose down --volumes

The container's internal listener binds to 0.0.0.0 so Docker port forwarding works. Do not change the host port publication to a public interface: the application has no remote-user authentication and is designed for a trusted local workstation. This is a local application deployment, not a hardened public internet service.

## Security and responsible use

- No secrets, credentials or external connections are required.
- Scenario construction validates enum values, dependency uniqueness and finite aggregate demand/capacity before execution; runtime modifier arithmetic fails explicitly on overflow.
- The result analyzer validates replication, seed and tick ranges, rejects duplicate observations and requires all reported metrics to be finite proportions in [0, 1].
- See [docs/security.md](docs/security.md) for the project's security boundaries and safe-use guidance.
- Generated experiment reports are local outputs and excluded from version control by default.
- Document and validate assumptions before using custom scenarios.
- Do not use uncalibrated MASIE results to direct emergency response, allocate real services or make public-safety decisions.

## Troubleshooting

| Symptom | Resolution |
| --- | --- |
| CMake not found | Install CMake 3.20+ and ensure it is on PATH. |
| No C++ compiler detected | Install a C++17 compiler and configure CMake again. |
| Python launcher cannot find the binary | Ensure the build completed; remove the build directory and rerun python main.py. |
| Unknown scenario or policy | Use the names listed in the command-line reference. |
| Invalid tick or replication count | Use 1-10000 ticks and 1-1000 replications. |
| Seed overflow | Use a smaller base seed or fewer replications. |
| CSV cannot be written | Choose a writable output directory and verify the path is not a directory. |
| CMake preset cannot find Ninja | Install Ninja or use direct CMake configure commands. |

## License

No license has been assigned to this repository. All rights remain with the repository owner unless a license is added explicitly.
