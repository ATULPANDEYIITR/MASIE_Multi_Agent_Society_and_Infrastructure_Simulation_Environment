import csv
import hashlib
import io
import json
import zipfile
import http.client
import json
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path

from masie_app.server import create_server
from masie_app.service import ApplicationService, validate_run_request


class ExperimentStudioTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.temp.name) / "data"
        self.started = threading.Event()
        self.release_runner = threading.Event()
        self.block_runner = False
        self.server = create_server(
            Path(self.temp.name) / "masie",
            self.data_dir,
            port=0,
            runner=self.fake_runner,
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.port = self.server.server_address[1]
        self.origin = f"http://127.0.0.1:{self.port}"

    def tearDown(self):
        self.release_runner.set()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.temp.cleanup()

    def fake_runner(self, binary, arguments, timeout):
        if self.block_runner:
            self.started.set()
            self.release_runner.wait(timeout=15)

        scenario = arguments[arguments.index("--scenario") + 1]
        policy = arguments[arguments.index("--policy") + 1]
        ticks = int(arguments[arguments.index("--ticks") + 1])
        replications = int(arguments[arguments.index("--replications") + 1])
        seed = int(arguments[arguments.index("--seed") + 1])
        output = Path(arguments[arguments.index("--output") + 1])
        output.parent.mkdir(parents=True, exist_ok=True)
        policies = ["none", "conservation", "microgrid", "combined"] if policy == "all" else [policy]

        with output.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow([
                "scenario", "policy", "replication", "seed", "tick",
                "average_wellbeing", "average_trust", "service_level",
                "total_demand", "total_served", "electricity_level",
                "water_level", "mobility_level", "healthcare_level",
            ])
            for selected_policy in policies:
                for replication in range(1, replications + 1):
                    for tick in range(1, ticks + 1):
                        writer.writerow([
                            scenario, selected_policy, replication, seed + replication - 1, tick,
                            0.72, 0.68, 0.75, 100.0, 75.0, 0.8, 0.7, 0.9, 0.6,
                        ])
        return subprocess.CompletedProcess(arguments, 0, "simulation complete", "")

    def request(self, method, path, payload=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        request_headers = dict(headers or {})
        body = None
        if payload is not None:
            body = json.dumps(payload)
            request_headers.setdefault("Content-Type", "application/json")
        connection.request(method, path, body=body, headers=request_headers)
        response = connection.getresponse()
        raw = response.read()
        result_headers = dict(response.getheaders())
        status = response.status
        connection.close()
        try:
            decoded = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            decoded = raw.decode("utf-8", errors="replace")
        return status, decoded, result_headers

    def post_run(self, payload):
        return self.request(
            "POST",
            "/api/runs",
            payload,
            {"Origin": self.origin},
        )

    def wait_for_run(self, run_id, timeout=3):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            status, record, _ = self.request("GET", f"/api/runs/{run_id}")
            if status == 200 and record["status"] in {"completed", "failed", "cancelled"}:
                return record
            time.sleep(0.02)
        self.fail("Experiment did not reach a terminal state before the test timeout.")

    def test_run_request_validation_and_defaults(self):
        self.assertEqual(
            validate_run_request({}),
            {"scenario": "baseline", "policy": "none", "ticks": 30, "replications": 50, "seed": 42},
        )
        with self.assertRaisesRegex(ValueError, "Choose one of"):
            validate_run_request({"scenario": "unknown"})
        with self.assertRaisesRegex(ValueError, "integer"):
            validate_run_request({"ticks": True})
        with self.assertRaisesRegex(ValueError, "between 1 and 1000"):
            validate_run_request({"ticks": 2001})
        with self.assertRaisesRegex(ValueError, "Unsupported request fields"):
            validate_run_request({"scenario": "stress", "output": "../../unsafe.csv"})
        with self.assertRaisesRegex(ValueError, "unsigned 64-bit range"):
            validate_run_request({"seed": (1 << 64) - 1, "replications": 2})

    def test_health_and_metadata_endpoints(self):
        status, health, headers = self.request("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(health["status"], "ok")
        self.assertIn("Content-Security-Policy", headers)
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        self.assertNotIn("Access-Control-Allow-Origin", headers)

        status, metadata, _ = self.request("GET", "/api/meta")
        self.assertEqual(status, 200)
        self.assertEqual(metadata["name"], "MASIE Experiment Studio")
        self.assertIn("stress", metadata["scenarios"])
        self.assertIn("all", metadata["policies"])

    def test_serves_browser_application_assets(self):
        for path, expected in [
            ("/", "MASIE Experiment Studio"),
            ("/app.js", "startExperiment"),
            ("/styles.css", "--page"),
            ("/favicon.svg", "<svg"),
        ]:
            with self.subTest(path=path):
                status, body, headers = self.request("GET", path)
                self.assertEqual(status, 200)
                self.assertIn(expected, body)
                self.assertIn("Content-Security-Policy", headers)

    def test_accepts_matching_origin_through_a_forwarded_host_port(self):
        forwarded_origin = "http://127.0.0.1:18765"
        status, health, _ = self.request(
            "GET",
            "/api/health",
            headers={"Host": "127.0.0.1:18765", "Origin": forwarded_origin},
        )
        self.assertEqual(status, 200)
        self.assertEqual(health["status"], "ok")

    def test_rejects_foreign_host_and_cross_origin_post(self):
        status, body, _ = self.request("GET", "/api/meta", headers={"Host": "attacker.example"})
        self.assertEqual(status, 403)
        status, body, _ = self.request(
            "POST",
            "/api/runs",
            {"scenario": "baseline"},
            {"Origin": f"http://attacker.example:{self.port}"},
        )
        self.assertEqual(status, 403)
        self.assertIn("local browser origin", body["error"])

    def test_rejects_state_change_without_an_origin_header(self):
        status, body, _ = self.request(
            "POST",
            "/api/runs",
            {"scenario": "baseline"},
        )
        self.assertEqual(status, 403)
        self.assertIn("local browser origin", body["error"])

    def test_rejects_invalid_content_type_and_request(self):
        status, body, _ = self.request(
            "POST", "/api/runs", {"scenario": "baseline"}, {"Origin": self.origin, "Content-Type": "text/plain"}
        )
        self.assertEqual(status, 400)
        status, body, _ = self.post_run({"scenario": "invalid"})
        self.assertEqual(status, 400)
        self.assertIn("Choose one of", body["error"])


    def test_templates_can_be_saved_updated_loaded_and_deleted(self):
        payload = {
            "name": "Stress baseline",
            "configuration": {
                "scenario": "stress", "policy": "all", "ticks": 12, "replications": 5, "seed": 2026
            },
        }
        status, saved, _ = self.request(
            "POST", "/api/templates", payload, {"Origin": self.origin}
        )
        self.assertEqual(status, 201)
        self.assertEqual(saved["name"], "Stress baseline")
        self.assertEqual(saved["configuration"]["scenario"], "stress")

        status, listed, _ = self.request("GET", "/api/templates")
        self.assertEqual(status, 200)
        self.assertEqual(len(listed["templates"]), 1)
        self.assertEqual(listed["templates"][0]["id"], saved["id"])

        payload["name"] = "stress baseline"
        payload["configuration"]["policy"] = "combined"
        status, updated, _ = self.request(
            "POST", "/api/templates", payload, {"Origin": self.origin}
        )
        self.assertEqual(status, 201)
        self.assertEqual(updated["id"], saved["id"])
        self.assertEqual(updated["configuration"]["policy"], "combined")

        status, deleted, _ = self.request(
            "DELETE", f"/api/templates/{saved['id']}", headers={"Origin": self.origin}
        )
        self.assertEqual(status, 200)
        self.assertTrue(deleted["deleted"])

    def test_templates_reject_invalid_configuration_and_name(self):
        for payload in [
            {"name": "", "configuration": {}},
            {"name": "Bad", "configuration": {"scenario": "unknown"}},
            {"name": "x" * 65, "configuration": {}},
        ]:
            status, body, _ = self.request(
                "POST", "/api/templates", payload, {"Origin": self.origin}
            )
            self.assertEqual(status, 400)

    def test_experiment_completes_persists_and_exports_csv(self):
        status, accepted, _ = self.post_run({
            "scenario": "stress", "policy": "combined", "ticks": 4, "replications": 3, "seed": 2026
        })
        self.assertEqual(status, 202)
        record = self.wait_for_run(accepted["id"])
        self.assertEqual(record["status"], "completed")
        self.assertEqual(record["exit_code"], 0)
        self.assertEqual(record["summary"]["final_tick"], 4)
        self.assertEqual(record["summary"]["replications"], 3)
        service = next(
            row for row in record["summary"]["metrics"]
            if row["metric"] == "service_level"
        )
        self.assertAlmostEqual(service["mean"], 0.75)

        status, history, _ = self.request("GET", "/api/runs?limit=10")
        self.assertEqual(status, 200)
        self.assertEqual(history["runs"][0]["id"], accepted["id"])

        status, csv_body, headers = self.request("GET", f"/api/runs/{accepted['id']}/csv")
        self.assertEqual(status, 200)
        self.assertIn("text/csv", headers["Content-Type"])
        self.assertIn("scenario,policy,replication,seed,tick", csv_body)
        self.assertTrue(self.server.application.export_path(accepted["id"]).is_file())

    def test_policy_matrix_is_summarized_as_four_matched_policies(self):
        status, accepted, _ = self.post_run({
            "scenario": "stress", "policy": "all", "ticks": 2, "replications": 2, "seed": 33
        })
        self.assertEqual(status, 202)
        record = self.wait_for_run(accepted["id"])
        self.assertEqual(record["status"], "completed")
        policies = {
            row["policy"] for row in record["summary"]["metrics"]
        }
        self.assertEqual(policies, {"none", "conservation", "microgrid", "combined"})
        conservation = next(
            row for row in record["summary"]["metrics"]
            if row["policy"] == "conservation" and row["metric"] == "service_level"
        )
        self.assertEqual(conservation["paired_comparisons"], 2)
        self.assertAlmostEqual(conservation["delta_vs_none_mean"], 0.0)

    def test_only_one_experiment_can_run_at_a_time(self):
        self.block_runner = True
        status, accepted, _ = self.post_run({
            "scenario": "baseline", "policy": "none", "ticks": 2, "replications": 1, "seed": 1
        })
        self.assertEqual(status, 202)
        self.assertTrue(self.started.wait(timeout=2))
        status, conflict, _ = self.post_run({"scenario": "growth"})
        self.assertEqual(status, 409)
        self.assertIn("Another experiment is running", conflict["error"])
        self.release_runner.set()
        self.assertEqual(self.wait_for_run(accepted["id"])["status"], "completed")


    def test_running_experiment_can_be_cancelled(self):
        self.block_runner = True
        status, accepted, _ = self.post_run({
            "scenario": "baseline", "policy": "none", "ticks": 3, "replications": 1, "seed": 1
        })
        self.assertEqual(status, 202)
        self.assertTrue(self.started.wait(timeout=2))
        status, cancelling, _ = self.request(
            "POST",
            f"/api/runs/{accepted['id']}/cancel",
            headers={"Origin": self.origin},
        )
        self.assertEqual(status, 200)
        self.assertEqual(cancelling["status"], "running")
        self.release_runner.set()
        record = self.wait_for_run(accepted["id"], timeout=15)
        self.assertEqual(record["status"], "cancelled")
        self.assertIn("cancelled", record["error"])
        self.assertIsNone(self.server.application.export_path(accepted["id"]))

    def test_completed_experiment_cannot_be_cancelled(self):
        status, accepted, _ = self.post_run({
            "scenario": "baseline", "policy": "none", "ticks": 2, "replications": 1, "seed": 12
        })
        self.assertEqual(status, 202)
        self.assertEqual(self.wait_for_run(accepted["id"])["status"], "completed")
        status, body, _ = self.request(
            "POST",
            f"/api/runs/{accepted['id']}/cancel",
            headers={"Origin": self.origin},
        )
        self.assertEqual(status, 409)
        self.assertIn("Only queued or running", body["error"])


    def test_matched_run_comparison_returns_paired_policy_effects(self):
        completed = []
        for policy in ("none", "combined"):
            status, accepted, _ = self.post_run({
                "scenario": "stress", "policy": policy, "ticks": 3, "replications": 2, "seed": 2026
            })
            self.assertEqual(status, 202)
            completed.append(self.wait_for_run(accepted["id"]))
        status, result, _ = self.request(
            "POST",
            "/api/compare",
            {"run_ids": [completed[0]["id"], completed[1]["id"]]},
            {"Origin": self.origin},
        )
        self.assertEqual(status, 200)
        self.assertEqual(result["reference"]["policy"], "none")
        self.assertEqual(result["candidate"]["policy"], "combined")
        service = next(item for item in result["metrics"] if item["metric"] == "service_level")
        self.assertEqual(service["paired_comparisons"], 2)
        self.assertAlmostEqual(service["delta_mean"], 0.0)

    def test_comparison_rejects_unmatched_experiment_configuration(self):
        first_status, first, _ = self.post_run({
            "scenario": "baseline", "policy": "none", "ticks": 2, "replications": 1, "seed": 7
        })
        self.assertEqual(first_status, 202)
        self.assertEqual(self.wait_for_run(first["id"])["status"], "completed")
        second_status, second, _ = self.post_run({
            "scenario": "growth", "policy": "combined", "ticks": 2, "replications": 1, "seed": 7
        })
        self.assertEqual(second_status, 202)
        self.assertEqual(self.wait_for_run(second["id"])["status"], "completed")
        status, body, _ = self.request(
            "POST", "/api/compare", {"run_ids": [first["id"], second["id"]]}, {"Origin": self.origin}
        )
        self.assertEqual(status, 400)
        self.assertIn("same scenario", body["error"])


    def test_portable_bundle_contains_manifest_summary_csv_and_checksum(self):
        status, accepted, _ = self.post_run({
            "scenario": "stress", "policy": "combined", "ticks": 3, "replications": 2, "seed": 77
        })
        self.assertEqual(status, 202)
        record = self.wait_for_run(accepted["id"])
        self.assertEqual(record["status"], "completed")
        bundle = self.server.application.build_bundle(record["id"])
        with zipfile.ZipFile(io.BytesIO(bundle)) as archive:
            self.assertEqual(set(archive.namelist()), {"manifest.json", "summary.json", "results.csv"})
            manifest = json.loads(archive.read("manifest.json"))
            summary = json.loads(archive.read("summary.json"))
            csv_data = archive.read("results.csv")
        self.assertEqual(manifest["bundle_format"], "masie-experiment-bundle")
        self.assertEqual(manifest["run"]["id"], record["id"])
        self.assertEqual(manifest["files"]["results.csv"]["sha256"], hashlib.sha256(csv_data).hexdigest())
        self.assertEqual(summary["replications"], 2)

    def test_standalone_report_includes_metrics_provenance_and_limitations(self):
        status, accepted, _ = self.post_run({
            "scenario": "stress", "policy": "combined", "ticks": 3, "replications": 2, "seed": 77
        })
        self.assertEqual(status, 202)
        record = self.wait_for_run(accepted["id"])
        report = self.server.application.render_report(record["id"])
        self.assertIn("<!doctype html>", report)
        self.assertIn("Overall service level", report)
        self.assertIn("Original CSV SHA-256", report)
        self.assertIn("not calibrated prediction intervals", report)
        self.assertNotIn("https://", report)

    def test_csv_export_is_not_available_for_unknown_runs(self):
        status, body, _ = self.request("GET", "/api/runs/00000000-0000-0000-0000-000000000000/csv")
        self.assertEqual(status, 404)
        self.assertIn("not available", body["error"])

    def test_application_restart_marks_interrupted_runs_failed(self):
        application = self.server.application
        run_id = "9b99cb4d-5fd3-45d4-989f-63f0d8ee5d21"
        with application._connection() as connection:
            connection.execute(
                """
                INSERT INTO runs (id, scenario, policy, ticks, replications, seed, status, created_at)
                VALUES (?, 'baseline', 'none', 3, 1, '1', 'running', '2026-01-01T00:00:00+00:00')
                """,
                (run_id,),
            )
        restarted = ApplicationService(Path(self.temp.name) / "masie", self.data_dir, runner=self.fake_runner)
        record = restarted.get_run(run_id)
        self.assertEqual(record["status"], "failed")
        self.assertIn("restarted", record["error"])


    def test_run_annotations_are_validated_searchable_and_pinned(self):
        status, accepted, _ = self.post_run({
            "scenario": "baseline", "policy": "none", "ticks": 2, "replications": 1, "seed": 91
        })
        self.assertEqual(status, 202)
        self.assertEqual(self.wait_for_run(accepted["id"])["status"], "completed")

        status, record, _ = self.request(
            "PATCH",
            f"/api/runs/{accepted['id']}/metadata",
            {
                "label": "  Paper baseline  ",
                "tags": ["reviewed", "paper-1", "REVIEWED"],
                "notes": "Primary baseline for the manuscript.",
                "pinned": True,
            },
            {"Origin": self.origin},
        )
        self.assertEqual(status, 200)
        self.assertEqual(record["label"], "Paper baseline")
        self.assertEqual(record["tags"], ["reviewed", "paper-1"])
        self.assertTrue(record["pinned"])

        result = self.server.application.search_runs(
            limit=1, scenario="baseline", policy="none", status="completed",
            query="paper baseline", pinned_only=True
        )
        self.assertEqual(result["total"], 1)
        self.assertEqual(result["runs"][0]["id"], accepted["id"])
        self.assertFalse(result["has_more"])

        status, body, _ = self.request(
            "PATCH",
            f"/api/runs/{accepted['id']}/metadata",
            {"tags": ["bad\n tag"]},
            {"Origin": self.origin},
        )
        self.assertEqual(status, 400)

    def test_history_filters_return_stable_pages_and_totals(self):
        run_ids = []
        for policy, seed in (("none", 11), ("combined", 12)):
            status, accepted, _ = self.post_run({
                "scenario": "stress", "policy": policy, "ticks": 2, "replications": 1, "seed": seed
            })
            self.assertEqual(status, 202)
            self.assertEqual(self.wait_for_run(accepted["id"])["status"], "completed")
            run_ids.append(accepted["id"])
        first = self.server.application.search_runs(limit=1, scenario="stress", status="completed", offset=0)
        second = self.server.application.search_runs(limit=1, scenario="stress", status="completed", offset=1)
        self.assertEqual(first["total"], 2)
        self.assertEqual(len(first["runs"]), 1)
        self.assertEqual(len(second["runs"]), 1)
        self.assertNotEqual(first["runs"][0]["id"], second["runs"][0]["id"])
        self.assertFalse(first["has_more"] is False)
        self.assertFalse(second["has_more"])

    def test_rerun_preserves_configuration_and_records_lineage(self):
        status, source, _ = self.post_run({
            "scenario": "recovery", "policy": "microgrid", "ticks": 3, "replications": 2, "seed": 606
        })
        self.assertEqual(status, 202)
        original = self.wait_for_run(source["id"])
        self.assertEqual(original["status"], "completed")

        status, rerun, _ = self.request(
            "POST", f"/api/runs/{source['id']}/rerun", headers={"Origin": self.origin}
        )
        self.assertEqual(status, 202)
        self.assertEqual(rerun["source_run_id"], source["id"])
        for field in ("scenario", "policy", "ticks", "replications", "seed"):
            self.assertEqual(rerun[field], original[field])
        completed = self.wait_for_run(rerun["id"])
        self.assertEqual(completed["status"], "completed")
        self.assertEqual(completed["source_run_id"], source["id"])

    def test_history_archive_contains_verified_csv_and_summary_files(self):
        completed = []
        for policy, seed in (("none", 17), ("conservation", 18)):
            status, accepted, _ = self.post_run({
                "scenario": "stress", "policy": policy, "ticks": 2, "replications": 1, "seed": seed
            })
            self.assertEqual(status, 202)
            completed.append(self.wait_for_run(accepted["id"]))
        archive_bytes = self.server.application.build_history_bundle()
        with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
            names = set(archive.namelist())
            self.assertIn("README.txt", names)
            self.assertIn("manifest.json", names)
            manifest = json.loads(archive.read("manifest.json"))
            self.assertEqual(manifest["bundle_format"], "masie-history-archive")
            self.assertEqual(manifest["included_runs"], 2)
            for record in completed:
                entry = next(item for item in manifest["runs"] if item["id"] == record["id"])
                csv_data = archive.read(f"runs/{record['id']}/results.csv")
                summary_data = archive.read(f"runs/{record['id']}/summary.json")
                self.assertEqual(
                    entry["files"]["results.csv"]["sha256"],
                    hashlib.sha256(csv_data).hexdigest(),
                )
                self.assertEqual(
                    entry["files"]["summary.json"]["sha256"],
                    hashlib.sha256(summary_data).hexdigest(),
                )

    def test_matched_comparison_includes_deterministic_bootstrap_interval(self):
        records = []
        for policy in ("none", "combined"):
            status, accepted, _ = self.post_run({
                "scenario": "stress", "policy": policy, "ticks": 2, "replications": 3, "seed": 909
            })
            self.assertEqual(status, 202)
            records.append(self.wait_for_run(accepted["id"]))
        first = self.server.application.compare_runs([records[0]["id"], records[1]["id"]])
        second = self.server.application.compare_runs([records[0]["id"], records[1]["id"]])
        self.assertEqual(first, second)
        for metric in first["metrics"]:
            interval = metric["delta_bootstrap_ci95"]
            self.assertEqual(len(interval), 2)
            self.assertLessEqual(interval[0], interval[1])


if __name__ == "__main__":
    unittest.main()
