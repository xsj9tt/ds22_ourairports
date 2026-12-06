"""Load stage: write the summary table to a CSV file."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


def load(summary_df: pd.DataFrame, out_path: str | Path) -> Path:
    """Write ``summary_df`` to ``out_path`` as CSV, creating the folder if needed.

    Returns:
        The path written.
    """
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    summary_df.to_csv(out, index=False)
    return out
