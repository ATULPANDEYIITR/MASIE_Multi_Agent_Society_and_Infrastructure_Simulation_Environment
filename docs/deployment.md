# MASIE Experiment Studio deployment guide

## Deployment model

MASIE is delivered as a local research application. The C++17 simulator is the execution engine. Python provides the browser API, experiment worker, SQLite history and CSV analysis. The browser UI is static and has no CDN or third-party JavaScript runtime dependency.

The supported deployment targets are:

1. A native local installation on a trusted workstation.
2. The optional Docker Compose deployment, with the HTTP port published only on host loopback.

The application is not designed as a public, multi-user web service. It does not include user accounts, remote authentication, role-based access, TLS termination or cloud-hosted storage.

## Native workstation

### Requirements

- Python 3.10 or newer.
- CMake 3.20 or newer.
- A C++17 toolchain supported by CMake.
- A modern browser with JavaScript enabled.

No third-party Python package installation is required.

### Start

From the repository root:

    python app.py

The app builds the native executable in build/ using the Release configuration when needed, then starts on:

    http://127.0.0.1:8765

The app binds to 127.0.0.1 by default. It does not automatically open a browser window.

### Configuration flags

| Argument | Default | Use |
| --- | --- | --- |
| --binary | not set | Use an existing simulator executable without building. |
| --build-dir | build/ | CMake build directory used when a native build is required. |
| --config | Release | Debug, Release or RelWithDebInfo. |
| --data-dir | data/ | SQLite database and experiment CSV export directory. |
| --host | 127.0.0.1 | HTTP bind interface. Keep the default for trusted local use. |
| --port | 8765 | Local HTTP port. |

A typical custom launch:

    python app.py --build-dir build --config Release --data-dir data --port 8765

The configured data directory contains the versioned SQLite catalog, SQLite WAL/SHM files while in use, and an exports/ directory of completed experiment CSV files. It is user data: back it up before cleanup or migration.

### Updating the native installation

Pull the desired repository branch, rebuild by running python app.py, and keep the data directory intact. SQLite schema changes are tracked with SQLite user_version. Future schema changes must introduce explicit migration logic instead of replacing the database. Schema version 2 adds saved experiment templates, and schema version 3 adds the cancelled run state while preserving existing run records.

## Docker Compose

Docker is optional. It can build the C++ simulator in a builder stage and copy only the executable and application runtime into the smaller runtime stage.

### Build and start

    docker compose up --build -d
    docker compose ps
    docker compose logs -f masie

Open:

    http://127.0.0.1:8765

The Compose configuration maps 127.0.0.1:8765 on the host to port 8765 in the container. The container itself binds its internal listener to 0.0.0.0 for port forwarding. Do not change the published host address to 0.0.0.0 or a public interface: this app does not authenticate remote users.

### Container hardening applied

- Multi-stage build: C++ compiler and CMake are not installed in the runtime image.
- Non-root UID/GID 10001 at runtime.
- Read-only root filesystem.
- Linux capabilities dropped.
- no-new-privileges enabled.
- A small tmpfs mounted at /tmp.
- Persistent named volume for /data.
- Docker health check against /api/health.
- Host port bound to loopback only.

### Stop and preserve data

    docker compose down

The named volume remains and is reused on the next start.

### Delete data deliberately

    docker compose down --volumes

This removes the named volume and the local experiment history/CSV exports. Treat it as a destructive operation.

### Back up the Docker data volume

On a machine with Docker and tar available:

    docker run --rm -v masie-data:/source:ro -v "$PWD:/backup" alpine:3.20 tar -czf /backup/masie-data-backup.tar.gz -C /source .

Restore only while the application is stopped, using a carefully reviewed archive:

    docker run --rm -v masie-data:/target -v "$PWD:/backup" alpine:3.20 tar -xzf /backup/masie-data-backup.tar.gz -C /target

For native deployments, back up the complete configured data directory while the app is stopped.

## Health and operational checks

- Health endpoint: GET /api/health.
- Application metadata: GET /api/meta.
- Recent experiments: GET /api/runs?limit=25.
- Container health: docker compose ps.
- Application logs: docker compose logs -f masie.

The app allows one active experiment per process, validates request sizes and fields, limits interactive runs to 1,000 ticks and 100 replications, applies a 15-minute run timeout, and rejects generated CSV output larger than 128 MiB.

## Recovery and troubleshooting

| Symptom | Suggested check |
| --- | --- |
| CMake not found | Install CMake 3.20+ and check PATH. |
| Compiler not found | Install a C++17 compiler and rerun python app.py. |
| Port already in use | Select another port with --port. |
| Browser cannot load the page | Confirm the server is running and use the exact local URL printed at startup. |
| API reports local browser origin error | Do not proxy the service through another hostname; use the same local host for the page and requests. |
| Experiment fails | Inspect the run's error field and the terminal/container logs. |
| Interrupted run after restart | The application marks queued/running records as failed on startup; start a new experiment. |
| CSV export missing | Only completed runs with a validated export expose a CSV download. |
| Docker container is unhealthy | Run docker compose logs -f masie and inspect port/volume permissions. |

## Production boundary

This setup is suitable for a local research workstation or a trusted internal test environment with controlled access. It must not be treated as a public internet deployment. A future remote deployment would require, at minimum, authenticated users, authorization, TLS termination, explicit network controls, abuse/rate limits, retention policy, secure multi-user run isolation, audit logging and a threat model appropriate to the hosting environment.
