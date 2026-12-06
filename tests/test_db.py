"""Tests for the optional MySQL load. No running database is needed."""

from __future__ import annotations

from unittest.mock import MagicMock

import pandas as pd
import pytest

from etl.db import TABLE_NAME, db_config_from_env, prepare_rows, write_rows
from etl.transform import OUTPUT_COLUMNS

SUMMARY = pd.DataFrame(
    [["NA", "Namibia", 4, 1, 1, 2], ["CH", "Switzerland", 3, 1, 1, 1]],
    columns=OUTPUT_COLUMNS,
)


def test_prepare_rows_returns_plain_python_tuples():
    rows = prepare_rows(SUMMARY)

    assert rows == [("NA", "Namibia", 4, 1, 1, 2), ("CH", "Switzerland", 3, 1, 1, 1)]
    assert all(type(v) in (str, int) for row in rows for v in row)


def test_write_rows_creates_table_upserts_and_commits():
    conn = MagicMock()
    cursor = conn.cursor.return_value
    rows = prepare_rows(SUMMARY)

    written = write_rows(conn, rows)

    assert written == 2
    create_sql = cursor.execute.call_args_list[0].args[0]
    assert f"CREATE TABLE IF NOT EXISTS {TABLE_NAME}" in create_sql
    upsert_sql, upsert_rows = cursor.executemany.call_args.args
    assert "ON DUPLICATE KEY UPDATE" in upsert_sql
    assert upsert_rows == rows
    delete_sql, delete_params = cursor.execute.call_args_list[1].args
    assert delete_sql.startswith(f"DELETE FROM {TABLE_NAME} WHERE country_code NOT IN")
    assert delete_params == ["NA", "CH"]
    conn.commit.assert_called_once()
    cursor.close.assert_called_once()


def test_db_config_reads_env_and_requires_variables():
    env = {"DB_HOST": "db", "DB_PORT": "3307", "DB_USER": "u", "DB_PASSWORD": "p", "DB_NAME": "n"}

    assert db_config_from_env(env) == {
        "host": "db", "port": 3307, "user": "u", "password": "p", "database": "n",
    }
    with pytest.raises(RuntimeError, match="DB_PASSWORD"):
        db_config_from_env({"DB_HOST": "db", "DB_USER": "u", "DB_NAME": "n"})
