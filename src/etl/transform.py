"""Transform stage: clean the airports and count them per country and type."""

from __future__ import annotations

import pandas as pd

AIRPORT_TYPES: list[str] = ["large_airport", "medium_airport", "small_airport"]
OUTPUT_COLUMNS: list[str] = [
    "country_code",
    "country_name",
    "airport_count",
    *AIRPORT_TYPES,
]


def drop_duplicate_airports(airports: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Drop rows whose ``id`` was already seen, keeping the first.

    Returns:
        The de-duplicated DataFrame and the number of rows removed.
    """
    deduped = airports.drop_duplicates(subset="id", keep="first")
    return deduped, len(airports) - len(deduped)


def filter_airport_types(airports: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Keep only large, medium and small airports.

    Heliports, seaplane bases, balloonports and closed sites are removed.

    Returns:
        The filtered DataFrame and the number of rows removed.
    """
    kept = airports[airports["type"].isin(AIRPORT_TYPES)]
    return kept, len(airports) - len(kept)


def reject_invalid_countries(
    airports: pd.DataFrame, countries: pd.DataFrame
) -> tuple[pd.DataFrame, int]:
    """Remove airports whose ``iso_country`` is blank or not a known code.

    Returns:
        The valid rows and the number of rejected rows.
    """
    code = airports["iso_country"].str.strip()
    valid_mask = (code != "") & code.isin(set(countries["code"]))
    valid = airports[valid_mask]
    return valid, len(airports) - len(valid)


def summarize_by_country(
    airports: pd.DataFrame, countries: pd.DataFrame
) -> pd.DataFrame:
    """Join country names and count airports per country and type.

    Only the needed columns are selected before the merge, because both
    tables have a ``name`` column (that would otherwise give name_x/name_y).

    Returns:
        A DataFrame with ``OUTPUT_COLUMNS``, sorted by airport_count
        descending and then country_code ascending.
    """
    left = airports[["iso_country", "type"]].rename(columns={"iso_country": "country_code"})
    right = countries[["code", "name"]].rename(
        columns={"code": "country_code", "name": "country_name"}
    )
    joined = left.merge(right, on="country_code", how="inner", validate="many_to_one")

    counts = (
        pd.crosstab([joined["country_code"], joined["country_name"]], joined["type"])
        .reindex(columns=AIRPORT_TYPES, fill_value=0)
        .reset_index()
    )
    counts.columns.name = None
    counts["airport_count"] = counts[AIRPORT_TYPES].sum(axis=1)
    counts = counts[OUTPUT_COLUMNS].astype(
        {col: "int64" for col in ["airport_count", *AIRPORT_TYPES]}
    )
    return counts.sort_values(
        ["airport_count", "country_code"], ascending=[False, True]
    ).reset_index(drop=True)


def transform(
    airports: pd.DataFrame, countries: pd.DataFrame
) -> tuple[pd.DataFrame, dict[str, int]]:
    """Run all transform steps in order.

    Returns:
        ``(summary_df, stats)`` where stats has duplicates_removed,
        filtered_by_type, rejected_invalid_country and airports_counted.
    """
    deduped, duplicates_removed = drop_duplicate_airports(airports)
    typed, filtered_by_type = filter_airport_types(deduped)
    valid, rejected = reject_invalid_countries(typed, countries)
    summary = summarize_by_country(valid, countries)
    stats = {
        "duplicates_removed": duplicates_removed,
        "filtered_by_type": filtered_by_type,
        "rejected_invalid_country": rejected,
        "airports_counted": int(summary["airport_count"].sum()),
    }
    return summary, stats
