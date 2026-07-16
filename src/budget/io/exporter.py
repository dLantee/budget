"""Writes derived, editable copies of transaction data for manual review.

Never touches the raw source files -- only the editable ``edited/`` layer.
"""

from pathlib import Path

import pandas as pd

from budget.money import to_decimal


def export_transactions(df: pd.DataFrame, output_folder: str | Path) -> list[Path]:
    """Write categorized transactions to per-source-file CSVs for manual review.

    One output file is written per distinct source_file value, using the same filename
    as the raw CSV it came from, so edits stay scoped to the same month/account the raw
    export covers. This is a derived review artifact, not raw source data — it never
    touches the raw CSVs transactions were loaded from — but once a file exists in
    output_folder it is left untouched on later calls, since by then it may hold manual
    category corrections or notes. To force a file to be regenerated, delete it first.
    Rows categorized "Ignore" (bank-internal noise — see CLAUDE.md) are dropped and
    never appear in the generated files; if that empties a source file entirely, no
    file is written for it. Dates are formatted as ISO 8601 (YYYY-MM-DD) strings.
    Returns the paths of files actually written (newly created only; pre-existing/
    skipped files are not included).
    """
    folder = Path(output_folder)
    folder.mkdir(parents=True, exist_ok=True)

    df = df[df["category"] != "Ignore"]

    written_paths = []
    for source_file, group in df.groupby("source_file"):
        output_path = folder / source_file
        if output_path.exists():
            continue

        out = group.copy()
        out["date"] = out["date"].dt.strftime("%Y-%m-%d")
        out.to_csv(output_path, index=False)
        written_paths.append(output_path)

    return written_paths


def combine_transactions(
    edited_folder: str | Path,
    combined_filename: str = "all_transactions.csv",
) -> pd.DataFrame:
    """Read all per-month files in edited_folder and combine them into one DataFrame.

    Lets the user review/annotate each month's file separately (via export_transactions,
    which never overwrites an existing file) while still getting one unified view for
    analysis. Excludes combined_filename itself from the files it reads, so re-running
    this doesn't fold its own prior output back in as a duplicate month. date is parsed
    to Timestamp and the money columns to Decimal, matching load_transactions's dtypes.
    The combined file is always fully rewritten on each call — unlike the per-month
    files, it isn't meant to be hand-edited directly, so there's nothing to protect by
    skipping it.

    Raises FileNotFoundError if edited_folder has no (other) CSV files yet.
    """
    folder = Path(edited_folder)
    csv_paths = sorted(p for p in folder.glob("*.csv") if p.name != combined_filename)
    if not csv_paths:
        raise FileNotFoundError(f"No CSV files found in {folder}")

    combined = pd.concat((pd.read_csv(p, dtype=str) for p in csv_paths), ignore_index=True)
    combined["notes"] = combined["notes"].fillna("")
    combined["date"] = pd.to_datetime(combined["date"], format="%Y-%m-%d")
    for col in ("debit", "credit", "net_amount", "balance"):
        combined[col] = combined[col].apply(to_decimal)
    combined = combined.sort_values(["account", "date"]).reset_index(drop=True)

    out = combined.copy()
    out["date"] = out["date"].dt.strftime("%Y-%m-%d")
    out.to_csv(folder / combined_filename, index=False)

    return combined


def save_transactions(df: pd.DataFrame, edited_folder: str | Path) -> list[Path]:
    """Write user-edited transactions back to their per-month files in edited_folder.

    Unlike export_transactions (which skips a file if it already exists, to protect
    manual edits from the automated pipeline), this always overwrites — it's the
    explicit "save my edits" action from an interactive review UI (e.g. a Streamlit
    data editor), so the caller's current in-memory state is the source of truth.
    Groups df by source_file and writes each group to that filename. Dates are
    formatted as ISO 8601 (YYYY-MM-DD) strings. Returns the paths written.
    """
    folder = Path(edited_folder)
    folder.mkdir(parents=True, exist_ok=True)

    written_paths = []
    for source_file, group in df.groupby("source_file"):
        out = group.copy()
        out["date"] = out["date"].dt.strftime("%Y-%m-%d")
        output_path = folder / source_file
        out.to_csv(output_path, index=False)
        written_paths.append(output_path)

    return written_paths


def apply_edits(full_df: pd.DataFrame, edited: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of full_df with category/notes taken from edited, matched by index.

    Save-prep for the review editor: the editor may show only a filtered subset, so edits
    must be merged back by row index (not position) or unshown rows would be clobbered.
    Only the `category` and `notes` columns are user-editable; everything else is preserved
    from full_df.
    """
    result = full_df.copy()
    result.loc[edited.index, "category"] = edited["category"]
    result.loc[edited.index, "notes"] = edited["notes"]
    return result
