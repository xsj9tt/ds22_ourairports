"""Run the full ETL pipeline: extract -> transform -> load (CSV, optional MySQL).

Usage (PYTHONPATH=src):
    python -m etl.pipeline [--airports PATH] [--countries PATH] [--out PATH] [--to-db]
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path
from typing import Any

from etl.extract import extract
from etl.load import load
from etl.transform import transform

DEFAULT_AIRPORTS = Path("data/airports_sample.csv")
DEFAULT_COUNTRIES = Path("data/countries_sample.csv")
DEFAULT_OUT = Path("output/airports_by_country.csv")


def run_pipeline(
    airports_path: str | Path = DEFAULT_AIRPORTS,
    countries_path: str | Path = DEFAULT_COUNTRIES,
    out_path: str | Path = DEFAULT_OUT,
    to_db: bool = False,
) -> dict[str, Any]:
    """Run every stage and return run metrics.

    Returns:
        A dict with records_read, duplicates_removed, filtered_by_type,
        rejected_invalid_country, airports_counted, records_written,
        db_rows_written (only when ``to_db``), output_path and elapsed_seconds.
    """
    start = time.perf_counter()
    airports, countries = extract(airports_path, countries_path)
    summary, stats = transform(airports, countries)
    written = load(summary, out_path)

    metrics: dict[str, Any] = {
        "records_read": len(airports),
        **stats,
        "records_written": len(summary),
        "output_path": str(written),
    }
    if to_db:
        from etl.db import load_to_db

        metrics["db_rows_written"] = load_to_db(summary)
    metrics["elapsed_seconds"] = round(time.perf_counter() - start, 3)
    return metrics


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point. Prints one metric per line."""
    parser = argparse.ArgumentParser(description="Count OurAirports airports per country.")
    parser.add_argument("--airports", type=Path, default=DEFAULT_AIRPORTS, help="airports CSV")
    parser.add_argument("--countries", type=Path, default=DEFAULT_COUNTRIES, help="countries CSV")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="output CSV path")
    parser.add_argument(
        "--to-db",
        action="store_true",
        help="also write to MySQL using DB_HOST/DB_PORT/DB_USER/DB_PASSWORD/DB_NAME",
    )
    args = parser.parse_args(argv)

    metrics = run_pipeline(args.airports, args.countries, args.out, to_db=args.to_db)
    for key, value in metrics.items():
        print(f"{key}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
