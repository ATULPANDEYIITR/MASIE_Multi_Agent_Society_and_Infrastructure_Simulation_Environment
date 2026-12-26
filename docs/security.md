# Security boundaries and safe use

## Application boundary

MASIE is a local command-line research simulator. It does not run a network service, expose an HTTP API, connect to a database, execute user-provided scripts, or require credentials. No authentication or role-based access layer is present or implied.

The C++ executable accepts a fixed set of command-line options and built-in scenario/policy names. Numeric limits are validated before simulation. The Python launcher invokes CMake and the simulator with argument arrays rather than constructing shell command strings.

## Input validation

The simulation library validates identifiers, supported enum values, agent and asset parameter bounds, dependency references, duplicate dependency edges, shock/intervention ranges, and finite derived aggregates. Runtime arithmetic that can be affected by combinations of valid modifiers is checked for overflow.

The experiment analyzer treats CSV input as data. It validates required columns, rejects duplicate headers and duplicate observation keys, checks replication/tick/seed limits and requires metric values to be finite proportions in [0, 1]. It does not evaluate formulas or execute CSV content.

## Files and generated output

The CLI and analyzer accept output paths from the local operator. Run them with a directory where the current user has write permission. Do not point output paths at system or shared files that should not be replaced. CSV reports can contain scenario outcomes; review them before sharing.

The repository ignores local environment files, build products and generated simulation results. There are no secrets to configure. Do not commit credentials or private datasets if future integrations are added.

## Responsible use and limitations

MASIE outputs depend on transparent, illustrative assumptions. The model has not been presented as calibrated infrastructure data or validated for emergency operations. Do not use its output to direct public-safety decisions, allocate real services or replace domain expertise.

## Reporting concerns

For a security concern in this research tool, avoid posting sensitive exploit details or private data in a public issue. Contact the repository maintainer through a private reporting channel before public disclosure.
