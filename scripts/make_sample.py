"""One-time helper that built the fixed sample files in data/.

It excerpts real rows from the full OurAirports CSVs and adds a duplicate row and
two clearly synthetic rows (blank country, unknown country "ZZ") for testing the
cleaning rules. The committed samples are the source of truth: do not re-run this
to "refresh" them, because the live data changes daily and the expected output in
expected/airports_by_country.csv was computed by hand from the committed samples.

Usage (from the repo root):
    python scripts/make_sample.py --airports airports.csv --countries countries.csv
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

# Real airport ids, in the order they appear in the sample.
AIRPORT_IDS: list[str] = [
    "3039",    # FYWH Hosea Kutako International (NA, large)
    "3024",    # FYAR Arandis (NA, medium)
    "315385",  # FYAA Ai-Ais (NA, small)
    "29539",   # FYAB Aroab B (NA, small)
    "5023",    # NZAA Auckland International (NZ, large)
    "5024",    # NZAP Taupo (NZ, medium)
    "42261",   # NZ-0001 Mesopotamia Station Airstrip (NZ, small)
    "595890",  # NZAW Auckland Harbour Water Aerodrome (NZ, seaplane_base)
    "315020",  # NZ-0023 Middlemore Hospital Helipad (NZ, heliport)
    "4490",    # LSGG Geneva International (CH, large)
    "4489",    # LSGC Les Eplatures (CH, medium)
    "316432",  # CH-0002 Croix de Coeur Altiport (CH, small)
    "324872",  # CH-0007 Ulrichen Air Base (CH, closed)
    "123",     # BIKF Keflavik International (IS, large)
    "118",     # BIBD Bildudalur (IS, medium)
    "2563",    # ELLX Luxembourg-Findel International (LU, large)
    "30188",   # ELNT Wiltz-Noertrange Airfield (LU, small)
]
DUPLICATE_ID = "5023"  # Auckland appears twice
COUNTRY_CODES: list[str] = ["NA", "NZ", "CH", "IS", "LU", "AD"]  # AD has no sample airports

SYNTHETIC_ROWS: list[dict[str, str]] = [
    {"id": "9900001", "ident": "TEST-BLANK", "type": "small_airport",
     "name": "Synthetic Test Airstrip (blank country)", "continent": "EU",
     "iso_country": "", "iso_region": "", "scheduled_service": "no"},
    {"id": "9900002", "ident": "TEST-ZZ", "type": "medium_airport",
     "name": "Synthetic Test Airport (unknown country ZZ)", "continent": "EU",
     "iso_country": "ZZ", "iso_region": "ZZ-U-A", "scheduled_service": "no"},
]


def build(airports_path: Path, countries_path: Path, out_dir: Path) -> None:
    """Write data/airports_sample.csv and data/countries_sample.csv."""
    airports = pd.read_csv(airports_path, dtype=str, keep_default_na=False)
    countries = pd.read_csv(countries_path, dtype=str, keep_default_na=False)

    real = airports.set_index("id").loc[AIRPORT_IDS].reset_index()
    dup = real[real["id"] == DUPLICATE_ID]
    synthetic = pd.DataFrame(SYNTHETIC_ROWS).reindex(columns=airports.columns, fill_value="")
    # Duplicate goes after the CH rows so it is not adjacent to the original.
    sample = pd.concat([real.iloc[:13], dup, real.iloc[13:], synthetic], ignore_index=True)
    sample = sample[airports.columns]

    country_sample = countries.set_index("code").loc[COUNTRY_CODES].reset_index()
    country_sample = country_sample[countries.columns]

    out_dir.mkdir(parents=True, exist_ok=True)
    sample.to_csv(out_dir / "airports_sample.csv", index=False)
    country_sample.to_csv(out_dir / "countries_sample.csv", index=False)
    print(f"wrote {len(sample)} airports and {len(country_sample)} countries to {out_dir}")


def main() -> None:
    """Parse arguments and build the samples."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--airports", type=Path, default=Path("airports.csv"))
    parser.add_argument("--countries", type=Path, default=Path("countries.csv"))
    parser.add_argument("--out-dir", type=Path, default=Path("data"))
    args = parser.parse_args()
    build(args.airports, args.countries, args.out_dir)


if __name__ == "__main__":
    main()
