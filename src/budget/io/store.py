"""Reading and writing the derived data layers, and merging user edits into them.

Two artifacts, each a single fixed-name file (never a glob — see config.DATASET_FILENAME):

    generated/transactions.csv  the auto layer: rebuilt from raw on every load, overwritable
    edited/transactions.csv     the overlay: ONLY rows the user gave a note or a manual
                                category. Everything else is reproducible from raw, so the
                                overlay stays small and a bad write can cost edits but never
                                the dataset.

Raw files are never touched.
"""

import os
from pathlib import Path

import pandas as pd

from budget.money import to_decimal
from budget.schema import AUTO, DATASET_COLUMNS, MANUAL, OVERLAY_COLUMNS

_MONEY_COLUMNS = ("debit", "credit", "net_amount", "balance")


def _write_csv(df: pd.DataFrame, path: str | Path) -> Path:
    """Write a DataFrame to CSV atomically, with ISO 8601 dates.

    Writes a sibling .tmp then os.replace()s it into place, so an interrupted write can't
    leave a half-file where the user's edits used to be.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    out = df.copy()
    if "date" in out.columns:
        out["date"] = pd.to_datetime(out["date"]).dt.strftime("%Y-%m-%d")

    tmp = path.with_suffix(path.suffix + ".tmp")
    out.to_csv(tmp, index=False)
    os.replace(tmp, path)
    return path


def write_dataset(df: pd.DataFrame, path: str | Path) -> Path:
    """Write the full generated dataset (all DATASET_COLUMNS)."""
    return _write_csv(df[list(DATASET_COLUMNS)], path)


def _restore_exclude_trend(df: pd.DataFrame) -> pd.DataFrame:
    """Parse exclude_trend back to bool, defaulting to False for CSVs written before it existed."""
    if "exclude_trend" not in df.columns:
        df["exclude_trend"] = False
    else:
        df["exclude_trend"] = df["exclude_trend"].fillna("False") == "True"
    return df


def read_dataset(path: str | Path) -> pd.DataFrame:
    """Read a full dataset back, restoring Timestamp and Decimal dtypes."""
    df = pd.read_csv(path, dtype=str)
    df["notes"] = df["notes"].fillna("")
    df["category_source"] = df["category_source"].fillna(AUTO)
    df = _restore_exclude_trend(df)
    df["date"] = pd.to_datetime(df["date"], format="%Y-%m-%d")
    for col in _MONEY_COLUMNS:
        df[col] = df[col].apply(to_decimal)
    return df[list(DATASET_COLUMNS)]


def build_overlay(df: pd.DataFrame) -> pd.DataFrame:
    """Reduce a working dataset to the rows worth persisting: a note, a manual category, or
    an exclude-trend flag.

    Blanking a note, resetting a category to auto, and unticking exclude_trend all drop the
    row from the overlay, which is what makes "reset to auto" work: the row simply stops
    overriding the generated value.
    """
    touched = (
        (df["notes"].fillna("").str.strip() != "")
        | (df["category_source"] == MANUAL)
        | df["exclude_trend"]
    )
    return df.loc[touched, list(OVERLAY_COLUMNS)]


def read_overlay(path: str | Path) -> pd.DataFrame | None:
    """Read the user-edit overlay, or None if it doesn't exist yet (a first run).

    Duplicate ids would make the merge ambiguous, so the last row for an id wins.
    """
    path = Path(path)
    if not path.exists():
        return None
    df = pd.read_csv(path, dtype=str)
    if df.empty:
        return None
    df["notes"] = df["notes"].fillna("")
    df["category_source"] = df["category_source"].fillna(AUTO)
    df = _restore_exclude_trend(df)
    return df.drop_duplicates(subset="id", keep="last")[list(OVERLAY_COLUMNS)]


def merge_overlay(auto: pd.DataFrame, overlay: pd.DataFrame | None) -> pd.DataFrame:
    """Layer the user's edits over the freshly generated data, matched by id.

    The auto frame is the row universe (a left join), so new raw rows always appear and a
    row whose raw file is gone drops out of the view. Notes and exclude_trend are always
    preserved. A manual category wins over both the keyword rules and reversal marking --
    that override is the user's escape hatch for a bad rule.
    """
    if overlay is None or overlay.empty:
        return auto[list(DATASET_COLUMNS)]

    out = auto.set_index("id")
    prior = overlay.set_index("id")
    common = out.index.intersection(prior.index)

    out.loc[common, "notes"] = prior.loc[common, "notes"]
    out.loc[common, "exclude_trend"] = prior.loc[common, "exclude_trend"]
    manual = common[prior.loc[common, "category_source"] == MANUAL]
    out.loc[manual, "category"] = prior.loc[manual, "category"]
    out.loc[manual, "category_source"] = MANUAL

    return out.reset_index()[list(DATASET_COLUMNS)]


def save_overlay(working: pd.DataFrame, path: str | Path) -> pd.DataFrame:
    """Persist the edits in `working`, keeping any that apply to rows it doesn't contain.

    `working` must be the FULL dataset, not a filtered view — it defines the current state
    of every row it holds, so a blanked note correctly disappears. Rows whose ids aren't in
    it (e.g. a raw file temporarily removed) keep their overlay entry rather than being
    pruned, so notes survive raw churn.

    Returns what was written, so callers can report how many rows they persisted.
    """
    fresh = build_overlay(working)
    prior = read_overlay(path)
    if prior is not None:
        orphans = prior[~prior["id"].isin(working["id"])]
        fresh = pd.concat([fresh, orphans], ignore_index=True)
    _write_csv(fresh, path)
    return fresh


def apply_edits(full: pd.DataFrame, edited: pd.DataFrame) -> pd.DataFrame:
    """Merge a review editor's returned rows back into the full dataset, matched by id.

    The editor shows a filtered subset and round-trips its values through Arrow, so only the
    user-editable columns are read back — taking the money columns back from it would risk
    Decimals returning as floats. Rows outside the view are untouched.

    Setting category_source to auto is how a user un-sticks a row: the category itself is
    left as-is here and reverts on the next load, when the generated value wins again.
    """
    result = full.set_index("id")
    incoming = edited.set_index("id")
    common = result.index.intersection(incoming.index)
    for column in ("category", "category_source", "notes", "exclude_trend"):
        result.loc[common, column] = incoming.loc[common, column]
    return result.reset_index()[list(DATASET_COLUMNS)]


def mark_manual_edits(before: pd.DataFrame, after: pd.DataFrame) -> pd.DataFrame:
    """Flag rows whose category the user just changed as manual, matched by id.

    Assumption: `before` and `after` are the editor's input and output, same ids. Editing a
    category implies ownership of it, so the user never has to set category_source by hand;
    setting it back to auto explicitly is the documented way to hand it back.
    """
    out = after.copy()
    prior = before.set_index("id")["category"]
    changed = out["id"].map(prior) != out["category"]
    out.loc[changed, "category_source"] = MANUAL
    return out
