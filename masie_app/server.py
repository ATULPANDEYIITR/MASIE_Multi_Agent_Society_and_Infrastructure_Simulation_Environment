"""Loopback-only HTTP server for MASIE Experiment Studio."""

from __future__ import annotations

import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from masie_app import __version__
from masie_app.service import (
    ApplicationService,
    MAX_REPLICATIONS,
    MAX_TICKS,
    POLICIES,
    SCENARIOS,
)

ROOT = Path(__file__).resolve().parents[1]
WEB_DIR = ROOT / "web"
MAX_REQUEST_BYTES = 16 * 1024
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


class MASIEHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class RequestHandler(BaseHTTPRequestHandler):
    server: MASIEHTTPServer

    def _send(
        self,
        status: int,
        body: bytes,
        content_type: str,
        extra: dict[str, str] | None = None,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        if not (extra and "Content-Security-Policy" in extra):
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; script-src 'self'; style-src 'self'; "
                "connect-src 'self'; img-src 'self' data:; base-uri 'none'; "
                "form-action 'self'; frame-ancestors 'none'; object-src 'none'",
            )
        if extra:
            for key, value in extra.items():
                self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, status: int, value: object) -> None:
        body = json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8")

    def _error(self, status: int, message: str) -> None:
        self._json(status, {"error": message})

    def _local_request_allowed(self, require_origin: bool = False) -> bool:
        host_header = self.headers.get("Host", "")
        try:
            host = urlsplit("http://" + host_header)
            if host.hostname not in LOCAL_HOSTS:
                return False
            if host.port is not None and not 1 <= host.port <= 65535:
                return False
        except ValueError:
            return False

        origin_header = self.headers.get("Origin")
        if not origin_header:
            return not require_origin
        try:
            origin = urlsplit(origin_header)
            if origin.scheme != "http" or origin.hostname not in LOCAL_HOSTS:
                return False
            if origin.port != host.port:
                return False
            if origin.hostname != host.hostname:
                return False
        except ValueError:
            return False
        return True

    def _guard(self, require_origin: bool = False) -> bool:
        if not self._local_request_allowed(require_origin=require_origin):
            self._error(403, "This local application accepts requests only from its local browser origin.")
            return False
        return True

    def _read_json(self) -> object:
        content_type = self.headers.get("Content-Type", "")
        if content_type.split(";", 1)[0].strip().lower() != "application/json":
            raise ValueError("Content-Type must be application/json.")
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            raise ValueError("Content-Length is required.")
        try:
            length = int(raw_length)
        except ValueError as error:
            raise ValueError("Invalid Content-Length.") from error
        if length < 1 or length > MAX_REQUEST_BYTES:
            raise ValueError(f"Request body must be between 1 and {MAX_REQUEST_BYTES} bytes.")
        body = self.rfile.read(length)
        if len(body) != length:
            raise ValueError("Incomplete request body.")
        try:
            return json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ValueError("Request body must contain valid UTF-8 JSON.") from error

    def do_GET(self) -> None:
        if not self._guard():
            return
        parsed = urlsplit(self.path)
        path = parsed.path

        if path == "/api/health":
            self._json(200, {"status": "ok", "version": __version__})
            return
        if path == "/api/meta":
            self._json(
                200,
                {
                    "name": "MASIE Experiment Studio",
                    "version": __version__,
                    "scenarios": list(SCENARIOS),
                    "policies": list(POLICIES),
                    "limits": {"ticks": MAX_TICKS, "replications": MAX_REPLICATIONS},
                },
            )
            return
        if path == "/api/templates":
            self._json(200, {"templates": self.server.application.list_templates()})
            return
        if path == "/api/exports/history":
            try:
                body = self.server.application.build_history_bundle()
            except ValueError as error:
                self._error(404, str(error))
                return
            self._send(
                200,
                body,
                "application/zip",
                {"Content-Disposition": 'attachment; filename="masie-history-archive.zip"'},
            )
            return
        if path == "/api/runs":
            query = parse_qs(parsed.query)
            try:
                limit = int(query.get("limit", ["25"])[0])
                offset = int(query.get("offset", ["0"])[0])
                pinned_value = query.get("pinned", ["0"])[0].lower()
                if pinned_value not in {"0", "1", "true", "false"}:
                    raise ValueError("Pinned filter must be 0 or 1.")
                result = self.server.application.search_runs(
                    limit=limit,
                    offset=offset,
                    scenario=query.get("scenario", [None])[0] or None,
                    policy=query.get("policy", [None])[0] or None,
                    status=query.get("status", [None])[0] or None,
                    query=query.get("q", [""])[0],
                    pinned_only=pinned_value in {"1", "true"},
                )
            except (ValueError, TypeError) as error:
                self._error(400, str(error))
                return
            self._json(200, result)
            return

        import re
        match = re.fullmatch(r"/api/runs/([0-9a-fA-F-]{36})(?:/(csv|bundle|report))?", path)
        if match:
            run_id = match.group(1)
            asset = match.group(2)
            if asset == "csv":
                csv_path = self.server.application.export_path(run_id)
                if csv_path is None:
                    self._error(404, "CSV export is not available for this run.")
                    return
                body = csv_path.read_bytes()
                self._send(
                    200,
                    body,
                    "text/csv; charset=utf-8",
                    {"Content-Disposition": f'attachment; filename="masie-{run_id}.csv"'},
                )
                return
            if asset == "bundle":
                try:
                    body = self.server.application.build_bundle(run_id)
                except ValueError as error:
                    self._error(404, str(error))
                    return
                self._send(
                    200,
                    body,
                    "application/zip",
                    {"Content-Disposition": f'attachment; filename="masie-{run_id}-bundle.zip"'},
                )
                return
            if asset == "report":
                try:
                    body = self.server.application.render_report(run_id).encode("utf-8")
                except ValueError as error:
                    self._error(404, str(error))
                    return
                self._send(
                    200,
                    body,
                    "text/html; charset=utf-8",
                    {
                        "Content-Disposition": f'attachment; filename="masie-{run_id}-report.html"',
                        "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'; object-src 'none'",
                    },
                )
                return
            record = self.server.application.get_run(run_id)
            if record is None:
                self._error(404, "Experiment not found.")
            else:
                self._json(200, record)
            return

        static_files = {
            "/": ("index.html", "text/html; charset=utf-8"),
            "/index.html": ("index.html", "text/html; charset=utf-8"),
            "/app.js": ("app.js", "text/javascript; charset=utf-8"),
            "/styles.css": ("styles.css", "text/css; charset=utf-8"),
            "/favicon.svg": ("favicon.svg", "image/svg+xml"),
        }
        static = static_files.get(path)
        if static:
            file_path = WEB_DIR / static[0]
            try:
                body = file_path.read_bytes()
            except OSError:
                self._error(500, "The application interface file is unavailable.")
                return
            self._send(200, body, static[1])
            return

        self._error(404, "Route not found.")

    def do_POST(self) -> None:
        if not self._guard(require_origin=True):
            return
        parsed = urlsplit(self.path)
        import re
        rerun_match = re.fullmatch(r"/api/runs/([0-9a-fA-F-]{36})/rerun", parsed.path)
        if rerun_match:
            try:
                record = self.server.application.rerun_run(rerun_match.group(1))
            except ValueError as error:
                self._error(400, str(error))
                return
            except RuntimeError as error:
                self._error(409, str(error))
                return
            except Exception:
                self._error(500, "The experiment could not be re-run.")
                return
            if record is None:
                self._error(404, "Source experiment not found.")
                return
            self._json(202, record)
            return

        cancel_match = re.fullmatch(r"/api/runs/([0-9a-fA-F-]{36})/cancel", parsed.path)
        if cancel_match:
            try:
                record = self.server.application.cancel_run(cancel_match.group(1))
            except ValueError as error:
                self._error(409, str(error))
                return
            except Exception:
                self._error(500, "The experiment could not be cancelled.")
                return
            if record is None:
                self._error(404, "Experiment not found.")
                return
            self._json(200, record)
            return

        try:
            payload = self._read_json()
            if parsed.path == "/api/compare":
                if not isinstance(payload, dict) or set(payload) != {"run_ids"}:
                    self._error(400, "Comparison request must contain only run_ids.")
                    return
                comparison = self.server.application.compare_runs(payload["run_ids"])
                self._json(200, comparison)
                return
            if parsed.path == "/api/templates":
                template = self.server.application.save_template(
                    payload.get("name") if isinstance(payload, dict) else None,
                    payload.get("configuration") if isinstance(payload, dict) else None,
                )
                self._json(201, template)
                return
            if parsed.path != "/api/runs":
                self._error(404, "Route not found.")
                return
            record = self.server.application.start_run(payload)
        except ValueError as error:
            self._error(400, str(error))
            return
        except RuntimeError as error:
            self._error(409, str(error))
            return
        except Exception:
            self._error(500, "The application could not start this experiment.")
            return
        self._json(202, record)


    def do_PATCH(self) -> None:
        if not self._guard(require_origin=True):
            return
        import re
        match = re.fullmatch(r"/api/runs/([0-9a-fA-F-]{36})/metadata", urlsplit(self.path).path)
        if not match:
            self._error(404, "Route not found.")
            return
        try:
            payload = self._read_json()
            record = self.server.application.update_run_metadata(match.group(1), payload)
        except ValueError as error:
            self._error(400, str(error))
            return
        except Exception:
            self._error(500, "Run metadata could not be saved.")
            return
        if record is None:
            self._error(404, "Experiment not found.")
            return
        self._json(200, record)

    def do_DELETE(self) -> None:
        if not self._guard(require_origin=True):
            return
        import re
        match = re.fullmatch(r"/api/templates/([0-9a-fA-F-]{36})", urlsplit(self.path).path)
        if not match:
            self._error(404, "Route not found.")
            return
        deleted = self.server.application.delete_template(match.group(1))
        if not deleted:
            self._error(404, "Template not found.")
            return
        self._json(200, {"deleted": True})

    def do_HEAD(self) -> None:
        self.do_GET()

    def log_message(self, format: str, *args: object) -> None:
        # Keep request logs local and avoid writing request bodies or query values.
        sys.stderr.write("MASIE local server: " + (format % args) + "\n")


def create_server(
    binary: Path,
    data_dir: Path,
    host: str = "127.0.0.1",
    port: int = 8765,
    runner=None,
) -> MASIEHTTPServer:
    server = MASIEHTTPServer((host, port), RequestHandler)
    server.application = ApplicationService(binary, data_dir, runner=runner)
    return server


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the MASIE local browser application.")
    parser.add_argument("--binary", type=Path, help="Use an existing MASIE executable instead of building it.")
    parser.add_argument("--build-dir", type=Path, default=ROOT / "build", help="CMake build directory.")
    parser.add_argument("--config", choices=("Debug", "Release", "RelWithDebInfo"), default="Release")
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data", help="Local database and export directory.")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address; default is loopback only.")
    parser.add_argument("--port", type=int, default=8765, help="HTTP port (1-65535).")
    args = parser.parse_args(argv)

    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")

    try:
        if args.binary:
            binary = args.binary.resolve()
            if not binary.is_file():
                raise RuntimeError(f"Simulator executable does not exist: {binary}")
        else:
            from main import build_simulator
            binary = build_simulator(args.build_dir.resolve(), args.config)

        server = create_server(binary, args.data_dir, args.host, args.port)
    except (OSError, RuntimeError, ValueError) as error:
        print(f"MASIE application error: {error}", file=sys.stderr)
        return 2

    address, port = server.server_address[:2]
    print(f"MASIE Experiment Studio {__version__}")
    print(f"Open http://127.0.0.1:{port} in your browser (server bound to {address}).")
    if address not in {"127.0.0.1", "::1", "localhost"}:
        print("WARNING: The server is not bound exclusively to loopback. Restrict network access externally.")
    try:
        server.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        print("\nShutting down MASIE Experiment Studio.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
