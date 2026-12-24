import csv
import tempfile
import unittest
from io import StringIO
from pathlib import Path

from tools.analyze_results import METRICS, analyze_file, write_summary


class ExperimentAnalysisTests(unittest.TestCase):
    def test_summarizes_last_tick_per_seeded_replication(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "experiment.csv"
            fields = ["scenario", "policy", "replication", "seed", "tick", *METRICS]
            rows = [
                ["stress", "combined", 1, 10, 1, 0.5, 0.6, 0.7, 0.4, 0.5, 0.6, 0.7],
                ["stress", "combined", 1, 10, 2, 0.7, 0.8, 0.9, 0.6, 0.7, 0.8, 0.9],
                ["stress", "combined", 2, 11, 1, 0.3, 0.4, 0.5, 0.2, 0.3, 0.4, 0.5],
                ["stress", "combined", 2, 11, 2, 0.5, 0.6, 0.7, 0.4, 0.5, 0.6, 0.7],
            ]
            with path.open("w", newline="", encoding="utf-8") as output:
                writer = csv.writer(output)
                writer.writerow(fields)
                writer.writerows(rows)

            result = analyze_file(path)
            service = next(row for row in result if row["metric"] == "service_level")
            self.assertEqual(service["replications"], 2)
            self.assertAlmostEqual(service["mean"], 0.6)
            self.assertAlmostEqual(service["sample_sd"], 0.1414213562, places=8)

    def test_rejects_missing_columns(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.csv"
            path.write_text("tick,service_level\n1,0.8\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                analyze_file(path)

    def test_preserves_replications_with_same_number_but_different_seed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "combined.csv"
            fields = ["scenario", "policy", "replication", "seed", "tick", *METRICS]
            rows = [
                ["stress", "none", 1, 10, 1, 0.2, 0.5, 0.5, 0.2, 0.3, 0.4, 0.5],
                ["stress", "none", 1, 10, 2, 0.4, 0.5, 0.5, 0.4, 0.3, 0.4, 0.5],
                ["stress", "none", 1, 20, 1, 0.6, 0.5, 0.5, 0.6, 0.3, 0.4, 0.5],
                ["stress", "none", 1, 20, 2, 0.8, 0.5, 0.5, 0.8, 0.3, 0.4, 0.5],
            ]
            with path.open("w", newline="", encoding="utf-8") as output:
                writer = csv.writer(output)
                writer.writerow(fields)
                writer.writerows(rows)
            result = analyze_file(path)
            service = next(row for row in result if row["metric"] == "service_level")
            self.assertEqual(service["replications"], 2)
            self.assertAlmostEqual(service["mean"], 0.6)

    def test_computes_paired_policy_effects_against_none(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "policy-matrix.csv"
            fields = ["scenario", "policy", "replication", "seed", "tick", *METRICS]
            rows = []
            values = [
                ("none", 10, 0.50),
                ("none", 11, 0.40),
                ("conservation", 10, 0.70),
                ("conservation", 11, 0.50),
            ]
            for policy, seed, service_level in values:
                metrics = [service_level, 0.6, 0.7, service_level, 0.5, 0.8, 0.9]
                rows.append(["stress", policy, 1, seed, 4, *metrics])
            with path.open("w", newline="", encoding="utf-8") as output:
                writer = csv.writer(output)
                writer.writerow(fields)
                writer.writerows(rows)

            result = analyze_file(path)
            conservation = next(
                row for row in result
                if row["policy"] == "conservation" and row["metric"] == "service_level"
            )
            self.assertEqual(conservation["paired_comparisons"], 2)
            self.assertAlmostEqual(conservation["delta_vs_none_mean"], 0.15)
            self.assertAlmostEqual(conservation["delta_vs_none_sample_sd"], 0.0707106781, places=8)

    def test_writes_a_csv_summary(self):
        stream = StringIO()
        rows = [{
            "scenario": "baseline", "policy": "none", "replications": 1,
            "metric": "service_level", "mean": 0.8, "sample_sd": 0.0,
            "p05": 0.8, "median": 0.8, "p95": 0.8,
        }]
        write_summary(rows, stream)
        self.assertIn("scenario,policy,replications,metric", stream.getvalue())
        self.assertIn("delta_vs_none_mean", stream.getvalue())
        self.assertIn("baseline,none,1,service_level", stream.getvalue())


if __name__ == "__main__":
    unittest.main()
