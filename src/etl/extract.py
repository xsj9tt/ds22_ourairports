"""Extract stage: read the OurAirports CSV files into DataFrames."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


def read_csv_as_text(path: str | Path) -> pd.DataFrame:
    """Read a CSV with every column as a string and no NA inference.

    ``keep_default_na=False`` is essential: by default pandas treats the
    string "NA" as missing, which would turn Namibia's country code into NaN
    and silently drop all Namibian airports.
    """
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")


def extract(
    airports_path: str | Path, countries_path: str | Path
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Read the airports and countries CSV files.

    Args:
        airports_path: Path to airports.csv (or the sample).
        countries_path: Path to countries.csv (or the sample).

    Returns:
        A tuple ``(airports_df, countries_df)`` with all values as strings.
    """
    airports = read_csv_as_text(airports_path)
    countries = read_csv_as_text(countries_path)
    return airports, countries
