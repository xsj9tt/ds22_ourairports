"""Optional load step: write the summary to a MySQL table (extra credit).

Connection settings come only from environment variables:
DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from typing import Any, Protocol

import pandas as pd

from etl.transform import OUTPUT_COLUMNS

TABLE_NAME = "airports_by_country"
REQUIRED_ENV: list[str] = ["DB_HOST", "DB_USER", "DB_PASSWORD", "DB_NAME"]

CREATE_TABLE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
    country_code   VARCHAR(2)   NOT NULL PRIMARY KEY,
    country_name   VARCHAR(128) NOT NULL,
    airport_count  INT          NOT NULL,
    large_airport  INT          NOT NULL,
    medium_airport INT          NOT NULL,
    small_airport  INT          NOT NULL
)
"""

# Upsert keyed on country_code so reruns update rows instead of duplicating them.
UPSERT_SQL = f"""
INSERT INTO {TABLE_NAME}
    (country_code, country_name, airport_count, large_airport, medium_airport, small_airport)
VALUES (%s, %s, %s, %s, %s, %s)
ON DUPLICATE KEY UPDATE
    country_name = VALUES(country_name),
    airport_count = VALUES(airport_count),
    large_airport = VALUES(large_airport),
    medium_airport = VALUES(medium_airport),
    small_airport = VALUES(small_airport)
"""


class Connection(Protocol):
    """The subset of a DB-API connection this module uses."""

    def cursor(self) -> Any: ...
    def commit(self) -> None: ...
    def close(self) -> None: ...


def db_config_from_env(env: Mapping[str, str] | None = None) -> dict[str, Any]:
    """Build pymysql connection kwargs from environment variables.

    Raises:
        RuntimeError: if a required variable is missing.
    """
    env = os.environ if env is None else env
    missing = [name for name in REQUIRED_ENV if not env.get(name)]
    if missing:
        raise RuntimeError(f"Missing database environment variables: {', '.join(missing)}")
    return {
        "host": env["DB_HOST"],
        "port": int(env.get("DB_PORT") or 3306),
        "user": env["DB_USER"],
        "password": env["DB_PASSWORD"],
        "database": env["DB_NAME"],
    }


def prepare_rows(summary_df: pd.DataFrame) -> list[tuple[str, str, int, int, int, int]]:
    """Convert the summary DataFrame into plain Python tuples for executemany.

    Values are cast to ``str``/``int`` so the driver never sees numpy types.
    """
    rows: list[tuple[str, str, int, int, int, int]] = []
    for rec in summary_df[OUTPUT_COLUMNS].itertuples(index=False):
        rows.append(
            (
                str(rec.country_code),
                str(rec.country_name),
                int(rec.airport_count),
                int(rec.large_airport),
                int(rec.medium_airport),
                int(rec.small_airport),
            )
        )
    return rows


def write_rows(conn: Connection, rows: list[tuple[str, str, int, int, int, int]]) -> int:
    """Create the table if needed and upsert ``rows``; returns len(rows).

    Countries no longer in the summary are deleted so the table mirrors the
    latest run exactly.
    """
    cur = conn.cursor()
    try:
        cur.execute(CREATE_TABLE_SQL)
        if rows:
            cur.executemany(UPSERT_SQL, rows)
            placeholders = ", ".join(["%s"] * len(rows))
            cur.execute(
                f"DELETE FROM {TABLE_NAME} WHERE country_code NOT IN ({placeholders})",
                [r[0] for r in rows],
            )
        else:
            cur.execute(f"DELETE FROM {TABLE_NAME}")
        conn.commit()
    finally:
        cur.close()
    return len(rows)


def load_to_db(summary_df: pd.DataFrame, env: Mapping[str, str] | None = None) -> int:
    """Connect using env vars and write the summary to MySQL; returns rows written."""
    import pymysql  # imported lazily so the CSV-only run never needs it

    conn = pymysql.connect(**db_config_from_env(env), connect_timeout=10)
    try:
        return write_rows(conn, prepare_rows(summary_df))
    finally:
        conn.close()
