# MASIE | Multi-Agent Society and Infrastructure Simulation Environment

**A deterministic, dependency-free agent-based simulator for exploring how society-level demand, infrastructure capacity, interdependencies and disruptions interact.**

MASIE models aggregated community and economic groups as agents, essential-service infrastructure as capacity-bearing assets, and disruptions as explicit scenario events. It reports service availability, population-weighted wellbeing and social trust across discrete simulation ticks.

> **Scope:** MASIE is a research and learning prototype. Its scenario outputs are not calibrated forecasts, emergency-response guidance or operational decisions.

## What it does

- Models five representative agent groups: households, high-vulnerability communities, local commerce, light industry and public services.
- Simulates electricity, water, mobility and healthcare demand.
- Models infrastructure reliability, health, recovery and dependencies between assets.
- Applies deterministic capacity-reduction events and temporary demand surges.
- Allocates constrained services with a weighted max-min fairness algorithm that respects demand and capacity limits.
- Tracks service levels, wellbeing and trust at every tick.
- Exports a CSV time series for analysis in Python, R, spreadsheets or BI tools.
- Builds on C++17 and the standard library, with CMake and a Python convenience launcher.

## Scenario gallery

| Scenario | What it explores |
| --- | --- |
| baseline | A balanced regional system with essential services and moderate capacity constraints. |
| growth | 18% population growth against unchanged infrastructure capacity. |
| stress | Electricity and water disruptions combined with an electricity demand surge. |
| recovery | A mobility disruption followed by asset recovery and service restoration. |

Scenarios are deterministic. Re-running the same scenario for the same number of ticks produces the same metrics.

## Quick start

### Requirements

- CMake 3.20 or newer
- A C++17 compiler (GCC 10+, Clang 12+, or a current MSVC toolchain recommended)
- Python 3.9+ only if using the Python launcher or its tests

No third-party C++ or Python packages are required. The project does not need API keys, credentials, a database or network access to run.

### Build with CMake

    cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
    cmake --build build --config Release --parallel

Run a simulation:

    ./build/masie --scenario baseline --ticks 30

On Windows, the executable is typically build/Release/masie.exe when using a multi-configuration generator.

### Run through Python

The launcher configures and builds the C++ executable, then forwards remaining arguments to it:

    python main.py --scenario stress --ticks 40 --output results/stress.csv

To use a custom build directory:

    python main.py --build-dir build/debug --config Debug --scenario recovery --ticks 25

### Install the native executable and development library

    cmake --install build --prefix ./install

The install step places the masie executable in the platform's binary directory, the static core library in the library directory and public headers in the include directory.

### CMake presets

    cmake --preset release
    cmake --build --preset release
    ctest --preset release

A debug preset is also available. Ninja must be installed to use the presets; the direct CMake commands work with the generator selected by CMake.

## Command-line reference

    masie [options]

    --scenario NAME   baseline | growth | stress | recovery (default: baseline)
    --ticks N         Number of ticks, from 1 to 10000 (default: 30)
    --output PATH     CSV report path (default: results/masie-results.csv)
    --no-csv          Do not write a CSV file
    --quiet           Print only the final summary
    --help            Show command help

Examples:

    ./build/masie --scenario baseline --ticks 100
    ./build/masie --scenario growth --ticks 60 --output results/growth.csv
    ./build/masie --scenario recovery --ticks 20 --no-csv

The default report is written to results/masie-results.csv. MASIE creates the parent directory when needed and returns a non-zero exit code with a clear error when arguments or file operations fail.

## Understanding the output

Each CSV row represents one tick:

| Column | Meaning |
| --- | --- |
| tick | 1-based simulation tick |
| average_wellbeing | Population-weighted agent wellbeing, bounded to [0, 1] |
| average_trust | Population-weighted social trust indicator, bounded to [0, 1] |
| service_level | Total served demand divided by total demand |
| total_demand | Aggregate demand for all modeled services |
| total_served | Aggregate demand met by modeled infrastructure |
| electricity_level | Fraction of electricity demand served |
| water_level | Fraction of water demand served |
| mobility_level | Fraction of mobility demand served |
| healthcare_level | Fraction of healthcare demand served |

A service level of 1.0 means all modeled demand was met for that tick. It does not imply that an actual region is resilient or risk-free.

## Model overview

An agent group has population, per-capita demand, priority, vulnerability, resilience, wellbeing and trust. An infrastructure asset supplies one service and has capacity, reliability, health, resilience, recovery rate and optional asset dependencies. A shock is either a capacity reduction on one asset or a temporary demand surge for one service.

For each tick, MASIE recovers asset health, applies scheduled shocks, computes dependency-adjusted capacity, calculates group demand and distributes available capacity. Allocation weights give greater consideration to priority and vulnerability while accounting for resilience. Group wellbeing and trust are updated from service satisfaction, then aggregate metrics are recorded.

Read docs/architecture.md for implementation details and docs/model-assumptions.md for limitations and interpretation guidance.

## Configuration

The current release uses four built-in scenarios and command-line configuration. No .env file is required. .env.example is included to make the absence of credentials and runtime secrets explicit. Edit or extend ScenarioFactory in src/simulation.cpp to add a scenario, and add tests for its behavior.

## Tests and quality checks

    cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DMASIE_BUILD_TESTS=ON
    cmake --build build --config Release --parallel
    ctest --test-dir build -C Release --output-on-failure
    python -m unittest discover -s tests -p "test_*.py" -v
    python -m py_compile main.py tests/test_launcher.py

The test suite covers scenario selection, service parsing, bounds, deterministic repeatability, shock response, demand/capacity invariants, invalid inputs and Python binary discovery. GitHub Actions runs the build and test suite on Linux, macOS and Windows for pushes and pull requests targeting main.

## Repository layout

    .
    ├── .github/workflows/ci.yml
    ├── docs/
    │   ├── architecture.md
    │   └── model-assumptions.md
    ├── include/masie/simulation.hpp
    ├── src/
    │   ├── main.cpp
    │   └── simulation.cpp
    ├── tests/
    │   ├── test_launcher.py
    │   └── test_simulation.cpp
    ├── CMakeLists.txt
    ├── CMakePresets.json
    ├── CHANGELOG.md
    ├── PLAN.md
    ├── PROGRESS.md
    ├── main.py
    └── README.md

## Deployment

MASIE is a local command-line simulation tool. There is no hosted service, web endpoint or production deployment target in the current scope. Build the executable for the target operating system and run it in the environment where the analysis is performed. CI validates compilation and tests; it does not publish binaries or deploy infrastructure.

## Security and responsible use

- No secrets, credentials or external connections are required.
- Generated simulation reports are local outputs and are excluded from version control by default.
- Validate and document assumptions before using custom scenarios.
- Do not use uncalibrated MASIE results to make safety-critical or public-service allocation decisions.

## Troubleshooting

| Symptom | Resolution |
| --- | --- |
| cmake: command not found | Install CMake 3.20+ and ensure it is on PATH. |
| No C++ compiler detected | Install a C++17 compiler and configure CMake again. |
| Python launcher cannot find the binary | Ensure the build completed; remove the build directory and rerun python main.py. |
| Unknown scenario | Use baseline, growth, stress or recovery. |
| Invalid tick count | Use a whole number between 1 and 10000. |
| CSV cannot be written | Choose a writable output directory and verify the path is not a directory. |
| CMake preset cannot find Ninja | Install Ninja or use the direct CMake configure command instead. |

## License

No license has been assigned to this repository. All rights remain with the repository owner unless a license is added explicitly.
