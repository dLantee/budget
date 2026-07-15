"""Writes derived, editable copies of transaction data for manual review."""

from pathlib import Path

import pandas as pd


def export_categorized_transactions(
    df: pd.DataFrame,
    output_folder: str | Path,
    filename: str = "categorized_transactions.csv",
) -> Path:
    """Write categorized transactions to a CSV for manual category review/correction.

    This is a derived review artifact, not raw source data: it overwrites the same
    file on each call (so re-running the notebook doesn't pile up duplicates), and it
    only ever writes into output_folder — it never touches the raw CSVs transactions
    were loaded from. Dates are formatted as ISO 8601 (YYYY-MM-DD) strings.
    """
    folder = Path(output_folder)
    folder.mkdir(parents=True, exist_ok=True)

    out = df.copy()
    out["date"] = out["date"].dt.strftime("%Y-%m-%d")

    output_path = folder / filename
    out.to_csv(output_path, index=False)
    return output_path
