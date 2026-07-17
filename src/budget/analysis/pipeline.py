"""The RAW -> GENERATED -> EDITED pipeline.

The single entry point the app (and any analysis) uses to get an analysis-ready DataFrame.
Raw files are only ever read.

Every load rebuilds the auto layer from raw and merges the user's overlay over it. There is
no "read edited, else read generated" shortcut: that would make a newly dropped-in raw file
invisible until someone remembered to press regenerate. Because the auto layer is always
rebuilt, "regenerate" is just a cache drop — it re-runs the current keyword rules while the
merge carries notes and manual categories across untouched.
"""

import pandas as pd

from budget.analysis.cleaning import mark_reversal_pairs
from budget.config import DataPaths
from budget.io.loader import load_transactions
from budget.io.store import merge_overlay, read_overlay, write_dataset


def build_auto(paths: DataPaths, keyword_map=None) -> pd.DataFrame:
    """Build the auto layer: raw -> identified -> categorized -> reversal-marked.

    Contains no user input, so it is safe to overwrite generated/ with it on every load.
    Reversal marking runs here, on the full frame (it pairs by description across files) and
    before any merge, so it can never clobber a manual category.
    """
    raw = load_transactions(paths.raw_folder, keyword_map)
    return mark_reversal_pairs(raw)


def build_dataset(paths: DataPaths = DataPaths(), keyword_map=None) -> pd.DataFrame:
    """Load raw -> write the generated cache -> layer the user's edits over it.

    Steps:
        1. build_auto           read raw, assign stable ids, categorize, mark reversals
        2. write_dataset        refresh generated/transactions.csv (a derived cache)
        3. read_overlay         the user's notes / manual categories, if any exist yet
        4. merge_overlay        auto is the row universe; the overlay only overrides

    Returns the analysis-ready DataFrame. Rows are never dropped — anything the rules judge
    non-spending is categorized Ignore and filtered at query time by aggregations.
    """
    auto = build_auto(paths, keyword_map)
    write_dataset(auto, paths.generated_file)
    return merge_overlay(auto, read_overlay(paths.edited_file))
