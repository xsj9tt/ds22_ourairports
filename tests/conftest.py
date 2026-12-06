"""Shared fixtures: paths to the fixed sample files (never the full CSVs)."""

from __future__ import annotations

from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def airports_sample() -> Path:
    """Path to the fixed 20-row airports sample."""
    return REPO_ROOT / "data" / "airports_sample.csv"


@pytest.fixture
def countries_sample() -> Path:
    """Path to the fixed 6-row countries sample."""
    return REPO_ROOT / "data" / "countries_sample.csv"


@pytest.fixture
def expected_csv() -> Path:
    """Path to the hand-computed expected output for the sample."""
    return REPO_ROOT / "expected" / "airports_by_country.csv"
