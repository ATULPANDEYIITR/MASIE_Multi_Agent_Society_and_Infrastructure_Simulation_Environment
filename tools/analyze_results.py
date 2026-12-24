"""Summarize the final tick of each MASIE Monte Carlo replication."""

from __future__ import annotations

import argparse
import csv
import math
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, TextIO

METRICS = (
    "service_level",
    "average_wellbeing",
    "average_trust",
    "electricity_level",
    "water_level",
    "mobility_level",
    "healthcare_level",
)
REQUIRED = {"scenario", "policy", "replication", "seed", "tick", *METRICS}


def quantile(sorted_values: list[float], probability: float) -> float:
    """Return a linearly interpolated sample quantile."""
    position = probability * (len(sorted_values) - 1)
    lower = math.floor(position)
    upper = math.ceil(position)
    fraction = position - lower
    return sorted_values[lower] + fraction * (sorted_values[upper] - sorted_values[lower])


def summarize(values: list[float]) -> dict[str, float]:
    """Calculate descriptive statistics for one final-tick metric."""
    if not values:
        raise ValueError("Cannot summarize an empty metric")
    mean = sum(values) / len(values)
    variance = (
        sum((value - mean) ** 2 for value in values) / (len(values) - 1)
        if len(values) > 1
        else 0.0
    )
    ordered = sorted(values)
    return {
        "mean": mean,
        "sample_sd": math.sqrt(variance),
        "p05": quantile(ordered, 0.05),
        "median": quantile(ordered, 0.50),
        "p95": quantile(ordered, 0.95),
    }


def analyze_file(path: Path) -> list[dict[str, Any]]:
    """Read a MASIE experiment CSV and summarize final observations per replication."""
    final_rows: dict[tuple[str, str, str, str], dict[str, Any]] = {}
    with path.open("r", newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        headers = set(reader.fieldnames or [])
        missing = sorted(REQUIRED - headers)
        if missing:
            raise ValueError("Input is not a MASIE experiment CSV; missing columns: " + ", ".join(missing))

        for line_number, row in enumerate(reader, start=2):
            try:
                key = (row["scenario"], row["policy"], row["replication"], row["seed"])
                tick = int(row["tick"])
                parsed = {metric: float(row[metric]) for metric in METRICS}
            except (TypeError, ValueError, KeyError) as error:
                raise ValueError(f"Invalid data on CSV line {line_number}: {error}") from error
            if tick < 1 or any(not math.isfinite(value) for value in parsed.values()):
                raise ValueError(f"Invalid tick or non-finite metric on CSV line {line_number}")
            current = final_rows.get(key)
            if current is None or tick > current["tick"]:
                final_rows[key] = {
                    "scenario": key[0],
                    "policy": key[1],
                    "replication": key[2],
                    "seed": key[3],
                    "tick": tick,
                    **parsed,
                }

    if not final_rows:
        raise ValueError("The experiment CSV has no data rows")

    grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for (scenario, policy, _replication, _seed), row in final_rows.items():
        grouped[(scenario, policy)].append(row)

    output: list[dict[str, Any]] = []
    for (scenario, policy), rows in sorted(grouped.items()):
        for metric in METRICS:
            stats = summarize([row[metric] for row in rows])
            output.append(
                {
                    "scenario": scenario,
                    "policy": policy,
                    "replications": len(rows),
                    "metric": metric,
                    **stats,
                }
            )
    return output


def write_summary(rows: list[dict[str, Any]], destination: TextIO) -> None:
    fields = ("scenario", "policy", "replications", "metric", "mean", "sample_sd", "p05", "median", "p95")
    writer = csv.DictWriter(destination, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="MASIE Monte Carlo CSV file")
    parser.add_argument("--output", type=Path, help="Write summary CSV to this path instead of stdout")
    args = parser.parse_args(argv)

    try:
        rows = analyze_file(args.input)
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            with args.output.open("w", newline="", encoding="utf-8") as destination:
                write_summary(rows, destination)
        else:
            write_summary(rows, sys.stdout)
    except (OSError, ValueError) as error:
        print(f"MASIE analysis error: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
