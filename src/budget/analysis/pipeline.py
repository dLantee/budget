"""The RAW -> EDITED -> cleaned dataset pipeline.

The single entry point the app (and any analysis) uses to get an analysis-ready
DataFrame. Raw files are only ever read; the editable layer lives in ``edited/``.
"""

from pathlib import Path

import pandas as pd

from budget.analysis.cleaning import remove_reversal_pairs
from budget.config import DEFAULT_DATA_FOLDER, EDITED_SUBDIR, RAW_SUBDIR
from budget.io.exporter import combine_transactions, export_transactions
from budget.io.loader import load_transactions


def build_dataset(
    data_folder: str | Path = DEFAULT_DATA_FOLDER,
    raw_subdir: str = RAW_SUBDIR,
    edited_subdir: str = EDITED_SUBDIR,
    keyword_map=None,
) -> pd.DataFrame:
    """Load raw -> write the editable layer (skip existing) -> combine -> clean.

    Steps:
        1. load_transactions(raw)          read the read-only raw exports (categorize with
                                           keyword_map, or the config default if None)
        2. export_transactions(edited)     create any missing per-month editable files
                                           (never overwrites; preserves manual edits)
        3. combine_transactions(edited)    read the editable layer back into one frame
        4. remove_reversal_pairs           drop in-full debit/credit reversals

    Returns the cleaned, analysis-ready DataFrame. Reversal removal happens in memory,
    so it applies regardless of what the per-month edited files contain.
    """
    root = Path(data_folder)
    raw_folder = root / raw_subdir
    edited_folder = root / edited_subdir

    raw_df = load_transactions(raw_folder, keyword_map)
    export_transactions(raw_df, edited_folder)
    combined = combine_transactions(edited_folder)
    return remove_reversal_pairs(combined)


def rebuild_dataset(
    data_folder: str | Path = DEFAULT_DATA_FOLDER,
    raw_subdir: str = RAW_SUBDIR,
    edited_subdir: str = EDITED_SUBDIR,
    keyword_map=None,
) -> pd.DataFrame:
    """DESTRUCTIVE: delete the editable layer, then rebuild it fresh from raw.

    Removes every CSV in edited/ and re-runs build_dataset, so the current keyword_map
    (e.g. updated in Settings) re-categorizes everything. This overwrites manual category
    and notes edits — only call it on an explicit, confirmed user action. Raw files are
    never touched.
    """
    edited_folder = Path(data_folder) / edited_subdir
    if edited_folder.exists():
        for csv in edited_folder.glob("*.csv"):
            csv.unlink()
    return build_dataset(data_folder, raw_subdir, edited_subdir, keyword_map)
