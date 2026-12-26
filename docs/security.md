# Security boundaries and safe use

## Application boundary

MASIE includes a local command-line simulator and an optional browser application. The browser service exposes a loopback-oriented HTTP API and stores local experiment history in SQLite. It does not provide remote-user accounts, authentication, role-based access, or a public internet service. No credentials are required.

The C++ executable accepts a fixed set of command-line options and built-in scenario/policy names. Numeric limits are validated before simulation. The Python launcher and local application invoke CMake/the simulator with argument arrays rather than constructing shell command strings. The browser application accepts only a small JSON request, limits body size, rejects unknown fields, validates all parameters, and allows only one active experiment per process.

## Input validation

The simulation library validates identifiers, supported enum values, agent and asset parameter bounds, dependency references, duplicate dependency edges, shock/intervention ranges, and finite derived aggregates. Runtime arithmetic that can be affected by combinations of valid modifiers is checked for overflow.

The experiment analyzer treats CSV input as data. It validates required columns, rejects duplicate headers and duplicate observation keys, checks replication/tick/seed limits and requires metric values to be finite proportions in [0, 1]. It does not evaluate formulas or execute CSV content. The app writes exports using generated UUID filenames under its own data directory and serves only CSV files associated with completed run records.

## Files and generated output

The CLI and analyzer accept output paths from the local operator. Run them with a directory where the current user has write permission. Do not point output paths at system or shared files that should not be replaced. CSV reports can contain scenario outcomes; review them before sharing.

The repository ignores local environment files, build products, generated simulation results and the default app data directory. SQLite history and CSV exports are local user data; keep the data directory or Docker volume protected and back it up before destructive cleanup. There are no secrets to configure. Do not commit credentials or private datasets if future integrations are added.

## Responsible use and limitations

MASIE outputs depend on transparent, illustrative assumptions. The model has not been presented as calibrated infrastructure data or validated for emergency operations. Do not use its output to direct public-safety decisions, allocate real services or replace domain expertise.

## Reporting concerns

For a security concern in this research tool, avoid posting sensitive exploit details or private data in a public issue. Contact the repository maintainer through a private reporting channel before public disclosure.


## Local HTTP security model

The native application binds to 127.0.0.1 by default. The HTTP layer accepts only local Host values and, for state-changing POST requests, requires an Origin matching the local browser host and port. It does not send permissive CORS headers. Responses include a restrictive Content Security Policy, frame denial, MIME-sniffing protection, same-origin resource policy, no-referrer policy, and no-store caching for the application and API responses.

The application is intentionally not an authenticated remote service. Do not bind it to a public or untrusted network. The Docker Compose file binds the published port to 127.0.0.1 on the host. The container itself listens on its internal interface for port forwarding; changing the published host address can expose an unauthenticated service.

The experiment API caps request bodies at 16 KiB, restricts dashboard experiments to 1,000 ticks and 100 replications, enforces a 15-minute process timeout and 128 MiB export limit, and permits one active run per process. The simulator CLI keeps its own higher limits for direct trusted local use. The server does not provide a general filesystem API or accept client-supplied output paths.


## Templates, comparisons and exports

Template names and settings are validated and stored with parameterized SQLite statements. Comparison requests accept exactly two run identifiers and enforce matched configuration before reading final seed-level observations. ZIP bundles are generated only from completed runs and contain a SHA-256 checksum for the original CSV. HTML reports escape all dynamic values and are served with a restrictive report-specific Content Security Policy. The app does not accept a user-supplied filesystem path for these exports.
