"""Parsers for raw bank account CSV exports. Reads only; never writes raw files."""

import re
from decimal import Decimal
from pathlib import Path

import pandas as pd

from budget.categorization.categorizer import categorize
from budget.money import to_decimal
from budget.schema import AUTO, DATASET_COLUMNS, assign_ids

_FILENAME_RE = re.compile(r"^\d{4}\.\d{2}_(?P<account>.+)\.csv$")
_COLUMNS = ["date_raw", "description", "debit", "credit", "balance"]


def _detect_date_format(sample: str) -> str:
    """Infer the strftime format of an export's date column from one sample value.

    Assumption: each source file uses a single, internally consistent date format.
    "all inclusive banking" exports use ISO 8601 (YYYY-MM-DD); "cash back" exports use
    MM/DD/YYYY. Distinguished here by separator character.
    """
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", sample):
        return "%Y-%m-%d"
    if re.fullmatch(r"\d{2}/\d{2}/\d{4}", sample):
        return "%m/%d/%Y"
    raise ValueError(f"Unrecognized date format in export: {sample!r}")


def _load_one_file(path: Path, keyword_map=None) -> pd.DataFrame:
    match = _FILENAME_RE.match(path.name)
    if not match:
        raise ValueError(
            f"Filename does not match expected 'YYYY.MM_<account name>.csv' pattern: {path.name!r}"
        )
    account = match.group("account")

    df = pd.read_csv(path, header=None, names=_COLUMNS, dtype=str)

    date_format = _detect_date_format(df["date_raw"].iloc[0].strip())
    df["date"] = pd.to_datetime(df["date_raw"], format=date_format)

    for col in ("debit", "credit", "balance"):
        df[col] = df[col].apply(to_decimal)
    df["net_amount"] = df.apply(
        lambda row: (row["credit"] or Decimal("0")) - (row["debit"] or Decimal("0")),
        axis=1,
    )

    df["account"] = account
    df["source_file"] = path.name
    df["category"] = df["description"].apply(lambda d: categorize(d, keyword_map))
    df["category_source"] = AUTO
    df["notes"] = ""
    df["exclude_trend"] = False

    # Identity is assigned here, on this file's native row order, before the caller concats
    # and sorts -- the occurrence index is positional, so ids must not depend on a sort.
    return assign_ids(df)[list(DATASET_COLUMNS)]


def load_transactions(data_folder: str | Path, keyword_map=None) -> pd.DataFrame:
    """Load and combine all raw account CSV exports in a folder into one DataFrame.

    Each source file is a monthly, headerless export named "YYYY.MM_<account name>.csv"
    with columns (date, description, debit, credit, balance). Debit reduces the running
    balance and credit increases it; net_amount = credit - debit (Decimal, cents-rounded).
    Dates are parsed to pandas Timestamps (ISO 8601 or MM/DD/YYYY source format, detected
    per file); format as ISO 8601 strings at display/export time. category is a best-effort
    keyword-based guess (see categorizer.categorize) using the categories defined in
    CLAUDE.md — not authoritative, review before relying on it for reporting, and marked
    category_source="auto" so a later regeneration is free to recompute it. notes is always
    blank and exclude_trend always False on load — both live in the edited/ overlay and are
    merged in by the pipeline, never by this loader. id is a stable content hash (see
    schema.assign_ids).

    Raises FileNotFoundError if the folder has no CSV files, and ValueError if a file's
    name or date column doesn't match the expected export format.
    """
    folder = Path(data_folder)
    csv_paths = sorted(folder.glob("*.csv"))
    if not csv_paths:
        raise FileNotFoundError(f"No CSV files found in {folder}")

    frames = [_load_one_file(path, keyword_map) for path in csv_paths]
    combined = pd.concat(frames, ignore_index=True)
    return combined.sort_values(["account", "date"]).reset_index(drop=True)
