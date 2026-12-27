"""Local experiment orchestration, persistence, and result analysis."""

from __future__ import annotations

import csv
import hashlib
import html
import io
import json
import random
import sqlite3
import zipfile
from contextlib import contextmanager
import subprocess
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterator

from tools.analyze_results import METRICS, analyze_file, summarize
from masie_app import __version__

ROOT = Path(__file__).resolve().parents[1]
SCENARIOS = ("baseline", "growth", "stress", "recovery")
POLICIES = ("none", "conservation", "microgrid", "combined", "all")
MAX_TICKS = 1000
MAX_REPLICATIONS = 100
MAX_SEED = (1 << 64) - 1
MAX_EXPORT_BYTES = 128 * 1024 * 1024
RUN_TIMEOUT_SECONDS = 900
MAX_HISTORY_BUNDLE_RUNS = 250
MAX_HISTORY_BUNDLE_BYTES = 256 * 1024 * 1024


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def validate_run_request(payload: Any) -> dict[str, Any]:
    """Validate a browser experiment request and return normalized values."""
    if not isinstance(payload, dict):
        raise ValueError("Request body must be a JSON object.")
    allowed = {"scenario", "policy", "ticks", "replications", "seed"}
    unknown = sorted(set(payload) - allowed)
    if unknown:
        raise ValueError("Unsupported request fields: " + ", ".join(unknown))

    scenario = payload.get("scenario", "baseline")
    policy = payload.get("policy", "none")
    if not isinstance(scenario, str) or scenario not in SCENARIOS:
        raise ValueError("Choose one of: " + ", ".join(SCENARIOS))
    if not isinstance(policy, str) or policy not in POLICIES:
        raise ValueError("Choose one of: " + ", ".join(POLICIES))

    values: dict[str, int] = {}
    bounds = {
        "ticks": (1, MAX_TICKS, 30),
        "replications": (1, MAX_REPLICATIONS, 50),
        "seed": (0, MAX_SEED, 42),
    }
    for name, (minimum, maximum, default) in bounds.items():
        value = payload.get(name, default)
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{name} must be an integer.")
        if not minimum <= value <= maximum:
            raise ValueError(f"{name} must be between {minimum} and {maximum}.")
        values[name] = value

    if values["seed"] + values["replications"] - 1 > MAX_SEED:
        raise ValueError("Seed plus replication count exceeds the unsigned 64-bit range.")

    return {"scenario": scenario, "policy": policy, **values}


def default_runner(binary: Path, arguments: list[str], timeout: int) -> subprocess.CompletedProcess[str]:
    """Invoke the simulator without a shell and capture diagnostic output."""
    return subprocess.run(
        [str(binary), *arguments],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )


class ApplicationService:
    """Single-run local application service backed by a SQLite catalog."""

    def __init__(
        self,
        binary: Path,
        data_dir: Path,
        runner: Callable[[Path, list[str], int], subprocess.CompletedProcess[str]] | None = None,
    ) -> None:
        self.binary = binary.resolve()
        self.data_dir = data_dir.resolve()
        self.exports_dir = self.data_dir / "exports"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.exports_dir.mkdir(parents=True, exist_ok=True)
        self.database_path = self.data_dir / "masie-app.sqlite3"
        self.runner = runner
        self._lock = threading.Lock()
        self._active_run_id: str | None = None
        self._processes: dict[str, subprocess.Popen[str]] = {}
        self._cancel_requested: set[str] = set()
        self._initialize_database()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 10000")
        return connection

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _initialize_database(self) -> None:
        with self._connection() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version > 4:
                raise RuntimeError(f"Unsupported MASIE application database version: {version}")
            if version == 0:
                connection.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS runs (
                        id TEXT PRIMARY KEY,
                        scenario TEXT NOT NULL,
                        policy TEXT NOT NULL,
                        ticks INTEGER NOT NULL,
                        replications INTEGER NOT NULL,
                        seed TEXT NOT NULL,
                        status TEXT NOT NULL CHECK (
                            status IN ('queued', 'running', 'completed', 'failed')
                        ),
                        created_at TEXT NOT NULL,
                        started_at TEXT,
                        finished_at TEXT,
                        exit_code INTEGER,
                        csv_file TEXT,
                        summary_json TEXT,
                        error TEXT
                    );
                    CREATE INDEX IF NOT EXISTS idx_runs_created_at
                        ON runs(created_at DESC);
                    PRAGMA user_version = 1;
                    """
                )
                version = 1
            if version == 1:
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS templates (
                        id TEXT PRIMARY KEY,
                        name TEXT NOT NULL COLLATE NOCASE UNIQUE,
                        scenario TEXT NOT NULL,
                        policy TEXT NOT NULL,
                        ticks INTEGER NOT NULL,
                        replications INTEGER NOT NULL,
                        seed TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    )
                    """
                )
                connection.execute("CREATE INDEX IF NOT EXISTS idx_templates_name ON templates(name COLLATE NOCASE)")
                connection.execute("PRAGMA user_version = 2")
                version = 2

            if version == 2:
                connection.execute("ALTER TABLE runs RENAME TO runs_before_cancel")
                connection.execute(
                    """
                    CREATE TABLE runs (
                        id TEXT PRIMARY KEY,
                        scenario TEXT NOT NULL,
                        policy TEXT NOT NULL,
                        ticks INTEGER NOT NULL,
                        replications INTEGER NOT NULL,
                        seed TEXT NOT NULL,
                        status TEXT NOT NULL CHECK (
                            status IN ('queued', 'running', 'completed', 'failed', 'cancelled')
                        ),
                        created_at TEXT NOT NULL,
                        started_at TEXT,
                        finished_at TEXT,
                        exit_code INTEGER,
                        csv_file TEXT,
                        summary_json TEXT,
                        error TEXT
                    )
                    """
                )
                connection.execute(
                    """
                    INSERT INTO runs (
                        id, scenario, policy, ticks, replications, seed, status,
                        created_at, started_at, finished_at, exit_code, csv_file,
                        summary_json, error
                    )
                    SELECT id, scenario, policy, ticks, replications, seed, status,
                           created_at, started_at, finished_at, exit_code, csv_file,
                           summary_json, error
                    FROM runs_before_cancel
                    """
                )
                connection.execute("DROP TABLE runs_before_cancel")
                connection.execute(
                    "CREATE INDEX IF NOT EXISTS idx_runs_created_at ON runs(created_at DESC)"
                )
                connection.execute("PRAGMA user_version = 3")
                version = 3


            if version == 3:
                connection.execute("ALTER TABLE runs ADD COLUMN label TEXT NOT NULL DEFAULT ''")
                connection.execute("ALTER TABLE runs ADD COLUMN tags_json TEXT NOT NULL DEFAULT '[]'")
                connection.execute("ALTER TABLE runs ADD COLUMN notes TEXT NOT NULL DEFAULT ''")
                connection.execute("ALTER TABLE runs ADD COLUMN pinned INTEGER NOT NULL DEFAULT 0 CHECK (pinned IN (0, 1))")
                connection.execute("ALTER TABLE runs ADD COLUMN source_run_id TEXT")
                connection.execute("ALTER TABLE runs ADD COLUMN updated_at TEXT NOT NULL DEFAULT ''")
                connection.execute(
                    "CREATE INDEX IF NOT EXISTS idx_runs_pinned_created_at ON runs(pinned DESC, created_at DESC)"
                )
                connection.execute("UPDATE runs SET updated_at = created_at WHERE updated_at = ''")
                connection.execute("PRAGMA user_version = 4")
                version = 4

            connection.execute(
                """
                UPDATE runs
                SET status = 'failed',
                    finished_at = ?,
                    error = 'Application restarted before this experiment finished.'
                WHERE status IN ('queued', 'running')
                """,
                (utc_now(),),
            )

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
        item = dict(row)
        summary = item.pop("summary_json", None)
        tags = item.pop("tags_json", "[]")
        item.pop("csv_file", None)
        item["summary"] = json.loads(summary) if summary else None
        item["tags"] = json.loads(tags) if tags else []
        item["pinned"] = bool(item.get("pinned", 0))
        return item

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        with self._connection() as connection:
            row = connection.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        return self._row_to_dict(row) if row else None

    def search_runs(
        self,
        limit: int = 25,
        offset: int = 0,
        scenario: str | None = None,
        policy: str | None = None,
        status: str | None = None,
        query: str | None = None,
        pinned_only: bool = False,
    ) -> dict[str, Any]:
        limit = max(1, min(int(limit), 50))
        offset = max(0, min(int(offset), 1_000_000))
        if scenario and scenario not in SCENARIOS:
            raise ValueError("Unsupported scenario filter.")
        if policy and policy not in POLICIES:
            raise ValueError("Unsupported policy filter.")
        allowed_statuses = {"queued", "running", "completed", "failed", "cancelled"}
        if status and status not in allowed_statuses:
            raise ValueError("Unsupported run status filter.")
        if not isinstance(pinned_only, bool):
            raise ValueError("Pinned filter must be boolean.")
        needle = query.strip() if isinstance(query, str) else ""
        if len(needle) > 80 or any(ord(character) < 32 for character in needle):
            raise ValueError("History search must be at most 80 printable characters.")

        clauses: list[str] = []
        parameters: list[Any] = []
        if scenario:
            clauses.append("scenario = ?")
            parameters.append(scenario)
        if policy:
            clauses.append("policy = ?")
            parameters.append(policy)
        if status:
            clauses.append("status = ?")
            parameters.append(status)
        if pinned_only:
            clauses.append("pinned = 1")
        if needle:
            pattern = "%" + needle.lower() + "%"
            clauses.append("(lower(id) LIKE ? OR lower(label) LIKE ? OR lower(notes) LIKE ? OR lower(tags_json) LIKE ?)")
            parameters.extend([pattern, pattern, pattern, pattern])
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        with self._connection() as connection:
            total = connection.execute("SELECT COUNT(*) FROM runs" + where, parameters).fetchone()[0]
            rows = connection.execute(
                "SELECT * FROM runs" + where +
                " ORDER BY pinned DESC, created_at DESC, id DESC LIMIT ? OFFSET ?",
                [*parameters, limit, offset],
            ).fetchall()
        runs = [self._row_to_dict(row) for row in rows]
        return {
            "runs": runs,
            "total": int(total),
            "offset": offset,
            "limit": limit,
            "has_more": offset + len(runs) < int(total),
        }

    def list_runs(self, limit: int = 20) -> list[dict[str, Any]]:
        return self.search_runs(limit=limit)["runs"]

    def update_run_metadata(self, run_id: str, payload: Any) -> dict[str, Any] | None:
        if not isinstance(payload, dict) or not payload:
            raise ValueError("Run metadata must be a non-empty JSON object.")
        allowed = {"label", "tags", "notes", "pinned"}
        unknown = sorted(set(payload) - allowed)
        if unknown:
            raise ValueError("Unsupported run metadata fields: " + ", ".join(unknown))
        updates: dict[str, Any] = {}
        if "label" in payload:
            label = payload["label"]
            if not isinstance(label, str):
                raise ValueError("Run label must be text.")
            label = label.strip()
            if len(label) > 100 or any(ord(character) < 32 or ord(character) == 127 for character in label):
                raise ValueError("Run label must be at most 100 printable characters.")
            updates["label"] = label
        if "tags" in payload:
            tags = payload["tags"]
            if not isinstance(tags, list) or len(tags) > 8:
                raise ValueError("Provide at most eight run tags.")
            normalized_tags: list[str] = []
            seen: set[str] = set()
            for tag in tags:
                if not isinstance(tag, str):
                    raise ValueError("Each run tag must be text.")
                clean = tag.strip()
                if not clean or len(clean) > 24 or any(ord(character) < 32 or ord(character) == 127 for character in clean):
                    raise ValueError("Each run tag must contain 1-24 printable characters.")
                key = clean.casefold()
                if key not in seen:
                    seen.add(key)
                    normalized_tags.append(clean)
            updates["tags_json"] = json.dumps(normalized_tags, ensure_ascii=False)
        if "notes" in payload:
            notes = payload["notes"]
            if not isinstance(notes, str) or len(notes) > 2000:
                raise ValueError("Run notes must be text up to 2,000 characters.")
            if any((ord(character) < 32 and character not in "\n\r\t") or ord(character) == 127 for character in notes):
                raise ValueError("Run notes contain unsupported control characters.")
            updates["notes"] = notes.strip()
        if "pinned" in payload:
            if not isinstance(payload["pinned"], bool):
                raise ValueError("Pinned must be true or false.")
            updates["pinned"] = int(payload["pinned"])
        if not updates:
            raise ValueError("No run metadata fields were supplied.")

        assignments = ", ".join(f"{column} = ?" for column in updates)
        values = list(updates.values())
        values.extend([utc_now(), run_id])
        with self._connection() as connection:
            cursor = connection.execute(
                f"UPDATE runs SET {assignments}, updated_at = ? WHERE id = ?",
                values,
            )
            if cursor.rowcount == 0:
                return None
        return self.get_run(run_id)

    def rerun_run(self, source_run_id: str) -> dict[str, Any] | None:
        source = self.get_run(source_run_id)
        if source is None:
            return None
        configuration = {
            "scenario": source["scenario"],
            "policy": source["policy"],
            "ticks": source["ticks"],
            "replications": source["replications"],
            "seed": int(source["seed"]),
        }
        return self.start_run(configuration, source_run_id=source_run_id)

    def list_templates(self) -> list[dict[str, Any]]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT * FROM templates ORDER BY name COLLATE NOCASE, id"
            ).fetchall()
        return [
            {
                "id": row["id"],
                "name": row["name"],
                "configuration": {
                    "scenario": row["scenario"],
                    "policy": row["policy"],
                    "ticks": row["ticks"],
                    "replications": row["replications"],
                    "seed": int(row["seed"]),
                },
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }
            for row in rows
        ]

    def save_template(self, name: Any, configuration: Any) -> dict[str, Any]:
        if not isinstance(name, str):
            raise ValueError("Template name must be text.")
        normalized_name = name.strip()
        if not normalized_name or len(normalized_name) > 64:
            raise ValueError("Template name must contain 1-64 characters.")
        if any(ord(character) < 32 for character in normalized_name):
            raise ValueError("Template name cannot contain control characters.")
        normalized = validate_run_request(configuration)
        now = utc_now()
        with self._connection() as connection:
            existing = connection.execute(
                "SELECT id, created_at FROM templates WHERE name = ? COLLATE NOCASE",
                (normalized_name,),
            ).fetchone()
            template_id = existing["id"] if existing else str(uuid.uuid4())
            created_at = existing["created_at"] if existing else now
            connection.execute(
                """
                INSERT INTO templates (
                    id, name, scenario, policy, ticks, replications, seed, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(name) DO UPDATE SET
                    scenario=excluded.scenario,
                    policy=excluded.policy,
                    ticks=excluded.ticks,
                    replications=excluded.replications,
                    seed=excluded.seed,
                    updated_at=excluded.updated_at
                """,
                (
                    template_id,
                    normalized_name,
                    normalized["scenario"],
                    normalized["policy"],
                    normalized["ticks"],
                    normalized["replications"],
                    str(normalized["seed"]),
                    created_at,
                    now,
                ),
            )
        return next(item for item in self.list_templates() if item["id"] == template_id)

    def delete_template(self, template_id: str) -> bool:
        with self._connection() as connection:
            cursor = connection.execute("DELETE FROM templates WHERE id = ?", (template_id,))
            return cursor.rowcount > 0

    @staticmethod
    def _read_final_observations(path: Path, expected_policy: str) -> dict[tuple[str, str], dict[str, float]]:
        """Read the final observed tick per (replication, seed) after shared CSV validation."""
        analyze_file(path)
        observations: dict[tuple[str, str], dict[str, float]] = {}
        with path.open("r", newline="", encoding="utf-8-sig") as source:
            reader = csv.DictReader(source, strict=True)
            for row in reader:
                if row.get("policy") != expected_policy:
                    continue
                key = (row["replication"], row["seed"])
                tick = int(row["tick"])
                existing = observations.get(key)
                if existing is None or tick > int(existing["_tick"]):
                    observations[key] = {
                        "_tick": float(tick),
                        **{metric: float(row[metric]) for metric in METRICS},
                    }
        return observations

    @staticmethod
    def _bootstrap_mean_interval(values: list[float], seed_material: str) -> list[float]:
        """Return a deterministic percentile-bootstrap interval for the paired mean."""
        if not values:
            raise ValueError("At least one paired observation is required.")
        if len(values) == 1:
            return [values[0], values[0]]
        seed = int(hashlib.sha256(seed_material.encode("utf-8")).hexdigest()[:16], 16)
        generator = random.Random(seed)
        means = [
            sum(generator.choices(values, k=len(values))) / len(values)
            for _ in range(2000)
        ]
        means.sort()

        def quantile(probability: float) -> float:
            position = probability * (len(means) - 1)
            lower = int(position)
            upper = min(lower + 1, len(means) - 1)
            fraction = position - lower
            return means[lower] + (means[upper] - means[lower]) * fraction

        return [quantile(0.025), quantile(0.975)]

    def compare_runs(self, run_ids: Any) -> dict[str, Any]:
        """Compare two matched-seed completed experiments using paired metric differences."""
        if not isinstance(run_ids, list) or len(run_ids) != 2:
            raise ValueError("Select exactly two experiment runs to compare.")
        if not all(isinstance(value, str) for value in run_ids):
            raise ValueError("Experiment identifiers must be text.")
        if run_ids[0] == run_ids[1]:
            raise ValueError("Choose two different experiment runs.")

        records = [self.get_run(run_id) for run_id in run_ids]
        if any(record is None for record in records):
            raise ValueError("One or both selected experiment runs do not exist.")
        reference, candidate = records
        assert reference is not None and candidate is not None
        if reference["status"] != "completed" or candidate["status"] != "completed":
            raise ValueError("Only completed experiments can be compared.")
        if reference["policy"] == "all" or candidate["policy"] == "all":
            raise ValueError("Compare individual policies, not an all-policy matrix run.")
        for field in ("scenario", "ticks", "replications", "seed"):
            if reference[field] != candidate[field]:
                raise ValueError(
                    "Runs must use the same scenario, ticks, replication count and base seed."
                )
        if reference["policy"] == candidate["policy"]:
            raise ValueError("Choose runs with different resilience policies.")

        reference_path = self.export_path(reference["id"])
        candidate_path = self.export_path(candidate["id"])
        if reference_path is None or candidate_path is None:
            raise ValueError("A completed run is missing its validated CSV export.")

        reference_values = self._read_final_observations(reference_path, reference["policy"])
        candidate_values = self._read_final_observations(candidate_path, candidate["policy"])
        shared_keys = sorted(set(reference_values) & set(candidate_values))
        if len(shared_keys) != reference["replications"] or len(shared_keys) != candidate["replications"]:
            raise ValueError("The selected runs do not contain a complete matched seed sequence.")

        metric_results: list[dict[str, Any]] = []
        for metric in METRICS:
            base_values = [reference_values[key][metric] for key in shared_keys]
            compared_values = [candidate_values[key][metric] for key in shared_keys]
            deltas = [compared_values[index] - base_values[index] for index in range(len(shared_keys))]
            base_stats = summarize(base_values)
            candidate_stats = summarize(compared_values)
            delta_stats = summarize(deltas)
            metric_results.append(
                {
                    "metric": metric,
                    "reference_mean": base_stats["mean"],
                    "candidate_mean": candidate_stats["mean"],
                    "delta_mean": delta_stats["mean"],
                    "delta_sample_sd": delta_stats["sample_sd"],
                    "delta_p05": delta_stats["p05"],
                    "delta_median": delta_stats["median"],
                    "delta_p95": delta_stats["p95"],
                    "delta_bootstrap_ci95": self._bootstrap_mean_interval(
                        deltas, reference["id"] + candidate["id"] + metric
                    ),
                    "paired_comparisons": len(shared_keys),
                }
            )
        return {
            "scenario": reference["scenario"],
            "ticks": reference["ticks"],
            "replications": reference["replications"],
            "seed": int(reference["seed"]),
            "reference": {"id": reference["id"], "policy": reference["policy"]},
            "candidate": {"id": candidate["id"], "policy": candidate["policy"]},
            "metrics": metric_results,
            "interpretation": (
                "Delta is candidate minus reference for matched replication seeds. "
                "The percentile-bootstrap interval is a descriptive resampling summary, not a calibrated "
                "real-world confidence interval or causal-effect estimate."
            ),
        }

    def build_history_bundle(self) -> bytes:
        """Archive up to 250 latest completed runs with per-file SHA-256 provenance."""
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT * FROM runs WHERE status='completed' ORDER BY created_at DESC, id DESC LIMIT ?",
                (MAX_HISTORY_BUNDLE_RUNS + 1,),
            ).fetchall()
        truncated = len(rows) > MAX_HISTORY_BUNDLE_RUNS
        rows = rows[:MAX_HISTORY_BUNDLE_RUNS]
        entries: list[dict[str, Any]] = []
        payloads: list[tuple[str, bytes, bytes]] = []
        total_bytes = 0
        for row in rows:
            record = self._row_to_dict(row)
            try:
                safe_id = str(uuid.UUID(record["id"]))
            except (ValueError, TypeError, AttributeError):
                continue
            csv_path = self.export_path(safe_id)
            if csv_path is None:
                continue
            csv_bytes = csv_path.read_bytes()
            summary_bytes = json.dumps(record["summary"], indent=2, allow_nan=False).encode("utf-8")
            total_bytes += len(csv_bytes) + len(summary_bytes)
            if total_bytes > MAX_HISTORY_BUNDLE_BYTES:
                raise ValueError("History archive exceeds the 256 MiB uncompressed export limit.")
            folder = "runs/" + safe_id + "/"
            payloads.append((folder, csv_bytes, summary_bytes))
            entries.append({
                "id": safe_id,
                "label": record.get("label", ""),
                "tags": record.get("tags", []),
                "pinned": bool(record.get("pinned")),
                "scenario": record["scenario"],
                "policy": record["policy"],
                "ticks": record["ticks"],
                "replications": record["replications"],
                "seed": record["seed"],
                "created_at": record["created_at"],
                "finished_at": record["finished_at"],
                "source_run_id": record.get("source_run_id"),
                "files": {
                    "results.csv": {
                        "bytes": len(csv_bytes),
                        "sha256": hashlib.sha256(csv_bytes).hexdigest(),
                    },
                    "summary.json": {
                        "bytes": len(summary_bytes),
                        "sha256": hashlib.sha256(summary_bytes).hexdigest(),
                    },
                },
            })
        if not entries:
            raise ValueError("No completed experiment exports are available for archiving.")
        manifest = {
            "bundle_format": "masie-history-archive",
            "bundle_version": 1,
            "application_version": __version__,
            "created_at": utc_now(),
            "included_runs": len(entries),
            "truncated": truncated,
            "runs": entries,
        }
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("README.txt", (
                "MASIE completed experiment history archive\n"
                "Each runs/<run-id>/ folder contains the original validated results.csv and summary.json.\n"
                "Verify each file using the SHA-256 values in manifest.json.\n"
                "The archive contains model outputs, not calibrated real-world forecasts.\n"
            ))
            archive.writestr("manifest.json", json.dumps(manifest, indent=2, allow_nan=False))
            for folder, csv_bytes, summary_bytes in payloads:
                archive.writestr(folder + "results.csv", csv_bytes)
                archive.writestr(folder + "summary.json", summary_bytes)
        return buffer.getvalue()

    def build_bundle(self, run_id: str) -> bytes:
        """Create a portable ZIP containing a manifest, summary and the original CSV."""
        record = self.get_run(run_id)
        csv_path = self.export_path(run_id)
        if record is None or csv_path is None:
            raise ValueError("A completed experiment with a validated CSV export is required.")
        csv_bytes = csv_path.read_bytes()
        manifest = {
            "bundle_format": "masie-experiment-bundle",
            "bundle_version": 1,
            "application_version": __version__,
            "created_at": utc_now(),
            "run": {
                "id": record["id"],
                "scenario": record["scenario"],
                "policy": record["policy"],
                "ticks": record["ticks"],
                "replications": record["replications"],
                "seed": record["seed"],
                "created_at": record["created_at"],
                "started_at": record["started_at"],
                "finished_at": record["finished_at"],
            },
            "files": {
                "results.csv": {
                    "bytes": len(csv_bytes),
                    "sha256": hashlib.sha256(csv_bytes).hexdigest(),
                }
            },
        }
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("manifest.json", json.dumps(manifest, indent=2, allow_nan=False))
            archive.writestr("summary.json", json.dumps(record["summary"], indent=2, allow_nan=False))
            archive.writestr("results.csv", csv_bytes)
        return buffer.getvalue()

    def render_report(self, run_id: str) -> str:
        """Render a self-contained HTML research report for a completed experiment."""
        record = self.get_run(run_id)
        csv_path = self.export_path(run_id)
        if record is None or csv_path is None or not record["summary"]:
            raise ValueError("A completed experiment with a validated summary is required.")
        summary = record["summary"]
        policies = sorted({row["policy"] for row in summary["metrics"]})
        labels = {
            "service_level": "Overall service level",
            "average_wellbeing": "Community wellbeing",
            "average_trust": "Social trust",
            "electricity_level": "Electricity availability",
            "water_level": "Water availability",
            "mobility_level": "Mobility availability",
            "healthcare_level": "Healthcare availability",
        }

        def safe(value: Any) -> str:
            return html.escape(str(value), quote=True)

        def percent(value: Any) -> str:
            return f"{float(value) * 100:.2f}%" if value is not None else "—"

        sections: list[str] = []
        for policy in policies:
            rows = [row for row in summary["metrics"] if row["policy"] == policy]
            table_rows = []
            for row in rows:
                paired_delta = percent(row.get("delta_vs_none_mean"))
                table_rows.append(
                    "<tr>"
                    f"<th scope='row'>{safe(labels.get(row['metric'], row['metric']))}</th>"
                    f"<td>{percent(row['mean'])}</td>"
                    f"<td>{percent(row['sample_sd'])}</td>"
                    f"<td>{percent(row['p05'])}</td>"
                    f"<td>{percent(row['median'])}</td>"
                    f"<td>{percent(row['p95'])}</td>"
                    f"<td>{paired_delta}</td>"
                    f"<td>{int(row.get('paired_comparisons', 0))}</td>"
                    "</tr>"
                )
            sections.append(
                f"<section><h2>Policy: {safe(policy)}</h2>"
                "<div class='table-wrap'><table><thead><tr>"
                "<th>Metric</th><th>Mean</th><th>Sample SD</th><th>5th percentile</th>"
                "<th>Median</th><th>95th percentile</th><th>Paired delta vs none</th><th>Paired n</th>"
                "</tr></thead><tbody>"
                + "".join(table_rows)
                + "</tbody></table></div></section>"
            )
        csv_hash = hashlib.sha256(csv_path.read_bytes()).hexdigest()
        return (
            "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width, initial-scale=1'>"
            f"<title>MASIE research report · {safe(record['id'])}</title>"
            "<style>"
            "body{font:15px/1.55 system-ui,sans-serif;margin:0;background:#f5f7fa;color:#182333}"
            "main{max-width:1160px;margin:32px auto;padding:0 20px}"
            "header,section,.caveat{background:#fff;border:1px solid #dce3ec;border-radius:12px;padding:20px;margin:18px 0}"
            "h1{font-size:28px;margin:0 0 6px}h2{font-size:18px;margin:0 0 12px}"
            ".muted{color:#607086;font-size:13px}.meta{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}"
            ".meta div{padding:10px;background:#f5f7fa;border-radius:8px}.meta small{display:block;color:#607086}"
            ".table-wrap{overflow-x:auto}table{border-collapse:collapse;width:100%;min-width:780px}"
            "th,td{text-align:left;padding:9px;border-bottom:1px solid #e6ebf1;font-size:12px}"
            "thead th{color:#526279;background:#f6f8fb}.caveat{border-left:4px solid #d46a62}"
            "code{overflow-wrap:anywhere}footer{color:#64748b;font-size:12px;padding:20px 0}"
            "</style></head><body><main>"
            "<header><p class='muted'>MASIE EXPERIMENT STUDIO · RESEARCH EXPORT</p>"
            "<h1>Experiment results report</h1>"
            "<p class='muted'>Generated by MASIE Experiment Studio version " + safe(__version__) + "</p>"
            "<div class='meta'>"
            f"<div><small>Experiment ID</small><strong>{safe(record['id'])}</strong></div>"
            f"<div><small>Scenario</small><strong>{safe(record['scenario'])}</strong></div>"
            f"<div><small>Policy</small><strong>{safe(record['policy'])}</strong></div>"
            f"<div><small>Ticks</small><strong>{int(record['ticks'])}</strong></div>"
            f"<div><small>Replications</small><strong>{int(record['replications'])}</strong></div>"
            f"<div><small>Base seed</small><strong>{safe(record['seed'])}</strong></div>"
            f"<div><small>Created</small><strong>{safe(record['created_at'])}</strong></div>"
            f"<div><small>Completed</small><strong>{safe(record['finished_at'])}</strong></div>"
            "</div></header>"
            + "".join(sections)
            + "<aside class='caveat'><h2>Interpretation and limitations</h2>"
            "<p>These statistics describe outputs from the selected MASIE model configuration and random seeds. "
            "Percentile ranges are descriptive simulation distributions, not calibrated prediction intervals or "
            "confidence intervals for a real population. Policy effects are illustrative model assumptions and "
            "must not be treated as measured causal effects or operational recommendations.</p>"
            "</aside>"
            f"<footer>Original CSV SHA-256: <code>{csv_hash}</code><br>"
            "Source of truth: the native MASIE C++ simulation engine.</footer>"
            "</main></body></html>"
        )

    def export_path(self, run_id: str) -> Path | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT status, csv_file FROM runs WHERE id = ?", (run_id,)
            ).fetchone()
        if not row or row["status"] != "completed" or not row["csv_file"]:
            return None
        # The database stores only a generated basename, never a client-supplied path.
        basename = row["csv_file"]
        if basename != f"{run_id}.csv":
            return None
        path = (self.exports_dir / basename).resolve()
        if path.parent != self.exports_dir.resolve() or not path.is_file():
            return None
        return path

    def start_run(self, raw_request: Any, source_run_id: str | None = None) -> dict[str, Any]:
        payload = validate_run_request(raw_request)
        if source_run_id is not None:
            try:
                source_run_id = str(uuid.UUID(source_run_id))
            except (ValueError, TypeError, AttributeError) as error:
                raise ValueError("Source experiment identifier is invalid.") from error
            if self.get_run(source_run_id) is None:
                raise ValueError("Source experiment does not exist.")
        run_id = str(uuid.uuid4())
        created_at = utc_now()

        with self._lock:
            if self._active_run_id is not None:
                active_record = self.get_run(self._active_run_id)
                if active_record is None or active_record["status"] not in {"queued", "running"}:
                    self._active_run_id = None
                else:
                    raise RuntimeError("Another experiment is running. Wait for it to finish before starting a new run.")
            with self._connection() as connection:
                connection.execute(
                    """
                    INSERT INTO runs (
                        id, scenario, policy, ticks, replications, seed, status, created_at,
                        source_run_id, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, 'queued', ?, ?, ?)
                    """,
                    (
                        run_id,
                        payload["scenario"],
                        payload["policy"],
                        payload["ticks"],
                        payload["replications"],
                        str(payload["seed"]),
                        created_at,
                        source_run_id,
                        created_at,
                    ),
                )
            self._active_run_id = run_id
            worker = threading.Thread(
                target=self._execute_run,
                args=(run_id, payload),
                daemon=True,
                name=f"masie-run-{run_id[:8]}",
            )
            try:
                worker.start()
            except Exception:
                self._active_run_id = None
                with self._connection() as connection:
                    connection.execute(
                        "UPDATE runs SET status='failed', finished_at=?, error=? WHERE id=?",
                        (utc_now(), "Could not start the experiment worker.", run_id),
                    )
                raise
        return self.get_run(run_id) or {"id": run_id, "status": "queued"}

    def _run_native(
        self,
        run_id: str,
        arguments: list[str],
        timeout: int,
    ) -> subprocess.CompletedProcess[str]:
        command = [str(self.binary), *arguments]
        process = subprocess.Popen(
            command,
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        with self._lock:
            self._processes[run_id] = process
            cancel_now = run_id in self._cancel_requested
        if cancel_now and process.poll() is None:
            process.terminate()
        try:
            stdout, stderr = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate()
            raise
        finally:
            with self._lock:
                self._processes.pop(run_id, None)
        return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)

    def cancel_run(self, run_id: str) -> dict[str, Any] | None:
        with self._lock:
            record = self.get_run(run_id)
            if record is None:
                return None
            if record["status"] not in {"queued", "running"}:
                raise ValueError("Only queued or running experiments can be cancelled.")
            self._cancel_requested.add(run_id)
            process = self._processes.get(run_id)
            if process is not None and process.poll() is None:
                try:
                    process.terminate()
                except ProcessLookupError:
                    pass
        return self.get_run(run_id)

    def _is_cancel_requested(self, run_id: str) -> bool:
        with self._lock:
            return run_id in self._cancel_requested

    def _mark_cancelled(self, run_id: str) -> None:
        with self._connection() as connection:
            connection.execute(
                """
                UPDATE runs
                SET status='cancelled', finished_at=?, exit_code=NULL,
                    error='Experiment cancelled by the local operator.'
                WHERE id=? AND status IN ('queued', 'running')
                """,
                (utc_now(), run_id),
            )

    def _execute_run(self, run_id: str, payload: dict[str, Any]) -> None:
        csv_path = self.exports_dir / f"{run_id}.csv"
        try:
            if self._is_cancel_requested(run_id):
                self._mark_cancelled(run_id)
                return
            with self._connection() as connection:
                connection.execute(
                    "UPDATE runs SET status='running', started_at=? WHERE id=?",
                    (utc_now(), run_id),
                )
            arguments = [
                "--scenario", payload["scenario"],
                "--policy", payload["policy"],
                "--ticks", str(payload["ticks"]),
                "--replications", str(payload["replications"]),
                "--seed", str(payload["seed"]),
                "--output", str(csv_path),
                "--quiet",
            ]
            completed = (
                self.runner(self.binary, arguments, RUN_TIMEOUT_SECONDS)
                if self.runner is not None
                else self._run_native(run_id, arguments, RUN_TIMEOUT_SECONDS)
            )
            if self._is_cancel_requested(run_id):
                self._mark_cancelled(run_id)
                csv_path.unlink(missing_ok=True)
                return
            if completed.returncode != 0:
                diagnostic = completed.stderr or completed.stdout or "Simulator returned a non-zero exit code."
                raise RuntimeError(diagnostic[-4000:])
            if not csv_path.is_file():
                raise RuntimeError("Simulator finished without producing an experiment CSV.")
            if csv_path.stat().st_size > MAX_EXPORT_BYTES:
                raise RuntimeError("Experiment output exceeded the application export-size limit.")

            summary_rows = analyze_file(csv_path)
            summary = {
                "metrics": summary_rows,
                "final_tick": payload["ticks"],
                "replications": payload["replications"],
                "scenario": payload["scenario"],
                "policy": payload["policy"],
            }
            with self._connection() as connection:
                connection.execute(
                    """
                    UPDATE runs
                    SET status='completed', finished_at=?, exit_code=0,
                        csv_file=?, summary_json=?, error=NULL
                    WHERE id=?
                    """,
                    (utc_now(), csv_path.name, json.dumps(summary, allow_nan=False), run_id),
                )
        except subprocess.TimeoutExpired:
            if self._is_cancel_requested(run_id):
                self._mark_cancelled(run_id)
            else:
                self._mark_failed(run_id, "Simulation exceeded the 15-minute application time limit.")
            csv_path.unlink(missing_ok=True)
        except Exception as error:
            if self._is_cancel_requested(run_id):
                self._mark_cancelled(run_id)
            else:
                self._mark_failed(run_id, str(error)[:4000])
            csv_path.unlink(missing_ok=True)
        finally:
            with self._lock:
                self._processes.pop(run_id, None)
                self._cancel_requested.discard(run_id)
                if self._active_run_id == run_id:
                    self._active_run_id = None

    def _mark_failed(self, run_id: str, message: str) -> None:
        with self._connection() as connection:
            connection.execute(
                """
                UPDATE runs SET status='failed', finished_at=?, exit_code=1, error=?
                WHERE id=?
                """,
                (utc_now(), message, run_id),
            )
