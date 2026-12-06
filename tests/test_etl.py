"""Tests for the extract, transform, load stages and the full pipeline."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from etl.extract import extract
from etl.load import load
from etl.pipeline import run_pipeline
from etl.transform import OUTPUT_COLUMNS, reject_invalid_countries, transform

AIRPORT_COLUMNS = [
    "id", "ident", "type", "name", "latitude_deg", "longitude_deg", "elevation_ft",
    "continent", "iso_country", "iso_region", "municipality", "scheduled_service",
    "icao_code", "iata_code", "gps_code", "local_code", "home_link", "wikipedia_link",
    "keywords",
]


def make_airports(rows: list[tuple[str, str, str]]) -> pd.DataFrame:
    """Build a tiny airports table from (id, type, iso_country) tuples."""
    return pd.DataFrame(
        [{"id": i, "type": t, "name": f"Airport {i}", "iso_country": c} for i, t, c in rows]
    )


COUNTRIES = pd.DataFrame(
    {"code": ["NA", "US", "FR"], "name": ["Namibia", "United States", "France"]}
)


def test_extract_sample_row_counts_columns_and_namibia_code(airports_sample, countries_sample):
    airports, countries = extract(airports_sample, countries_sample)

    assert airports.shape == (20, 19)
    assert list(airports.columns) == AIRPORT_COLUMNS
    assert list(countries.columns) == ["id", "code", "name", "continent", "wikipedia_link", "keywords"]
    assert len(countries) == 6
    assert (airports["iso_country"] == "NA").sum() == 4
    assert "NA" in set(countries["code"])
    assert not airports.isna().any().any()
    assert not countries.isna().any().any()


def test_transform_counts_per_country_and_type_with_stats():
    airports = make_airports([
        ("1", "large_airport", "US"),
        ("2", "medium_airport", "US"),
        ("3", "small_airport", "US"),
        ("3", "small_airport", "US"),   # duplicate id
        ("4", "small_airport", "FR"),
        ("5", "heliport", "FR"),        # wrong type
        ("6", "closed", "US"),          # wrong type
        ("7", "seaplane_base", "NA"),   # wrong type
    ])

    summary, stats = transform(airports, COUNTRIES)

    assert list(summary.columns) == OUTPUT_COLUMNS
    assert summary.to_dict("records") == [
        {"country_code": "US", "country_name": "United States", "airport_count": 3,
         "large_airport": 1, "medium_airport": 1, "small_airport": 1},
        {"country_code": "FR", "country_name": "France", "airport_count": 1,
         "large_airport": 0, "medium_airport": 0, "small_airport": 1},
    ]
    assert stats == {
        "duplicates_removed": 1,
        "filtered_by_type": 3,
        "rejected_invalid_country": 0,
        "airports_counted": 4,
    }


def test_blank_and_unknown_country_codes_are_rejected():
    airports = make_airports([
        ("1", "small_airport", "US"),
        ("2", "small_airport", ""),
        ("3", "small_airport", "  "),
        ("4", "large_airport", "ZZ"),
    ])

    valid, rejected = reject_invalid_countries(airports, COUNTRIES)
    summary, stats = transform(airports, COUNTRIES)

    assert rejected == 3
    assert list(valid["id"]) == ["1"]
    assert stats["rejected_invalid_country"] == 3
    assert list(summary["country_code"]) == ["US"]


def test_namibia_code_na_is_not_treated_as_missing(tmp_path: Path):
    airports_csv = tmp_path / "airports.csv"
    countries_csv = tmp_path / "countries.csv"
    airports_csv.write_text(
        "id,type,name,iso_country\n"
        "1,large_airport,Hosea Kutako International Airport,NA\n"
        "2,small_airport,Ai-Ais Airport,NA\n",
        encoding="utf-8",
    )
    countries_csv.write_text("id,code,name\n302591,NA,Namibia\n", encoding="utf-8")

    airports, countries = extract(airports_csv, countries_csv)
    summary, stats = transform(airports, countries)

    assert list(airports["iso_country"]) == ["NA", "NA"]
    assert countries.loc[0, "code"] == "NA"
    assert stats["rejected_invalid_country"] == 0
    assert summary.to_dict("records") == [
        {"country_code": "NA", "country_name": "Namibia", "airport_count": 2,
         "large_airport": 1, "medium_airport": 0, "small_airport": 1},
    ]


def test_load_creates_folder_and_writes_csv(tmp_path: Path):
    summary = pd.DataFrame(
        [["NA", "Namibia", 2, 1, 0, 1], ["FR", "France", 1, 0, 1, 0]],
        columns=OUTPUT_COLUMNS,
    )
    out = tmp_path / "nested" / "dir" / "airports_by_country.csv"

    written = load(summary, out)
    back = pd.read_csv(out, dtype=str, keep_default_na=False)

    assert written == out
    assert out.exists()
    assert list(back.columns) == OUTPUT_COLUMNS
    assert back.values.tolist() == [
        ["NA", "Namibia", "2", "1", "0", "1"],
        ["FR", "France", "1", "0", "1", "0"],
    ]


def test_full_pipeline_on_sample_matches_expected(
    tmp_path: Path, airports_sample, countries_sample, expected_csv
):
    out = tmp_path / "output" / "airports_by_country.csv"

    metrics = run_pipeline(airports_sample, countries_sample, out)

    assert out.read_text(encoding="utf-8") == expected_csv.read_text(encoding="utf-8")
    assert {k: v for k, v in metrics.items() if k not in ("elapsed_seconds", "output_path")} == {
        "records_read": 20,
        "duplicates_removed": 1,
        "filtered_by_type": 3,
        "rejected_invalid_country": 2,
        "airports_counted": 14,
        "records_written": 5,
    }
    assert metrics["elapsed_seconds"] >= 0
    # Andorra is in countries_sample.csv but has no airports in the sample.
    assert "AD" not in pd.read_csv(out, keep_default_na=False)["country_code"].tolist()
