"""Parsers for raw TD bank account CSV exports."""

import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pandas as pd

from categorizer import categorize

_FILENAME_RE = re.compile(r"^\d{4}\.\d{2}_(?P<account>.+)\.csv$")
_COLUMNS = ["date_raw", "description", "debit", "credit", "balance"]


def _detect_date_format(sample: str) -> str:
    """Infer the strftime format of a TD export's date column from one sample value.

    Assumption: each source file uses a single, internally consistent date format.
    TD's "all inclusive banking" exports use ISO 8601 (YYYY-MM-DD); its "cash back"
    exports use MM/DD/YYYY. Distinguished here by separator character.
    """
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", sample):
        return "%Y-%m-%d"
    if re.fullmatch(r"\d{2}/\d{2}/\d{4}", sample):
        return "%m/%d/%Y"
    raise ValueError(f"Unrecognized date format in TD export: {sample!r}")


def _to_decimal(value) -> Decimal | None:
    """Convert a raw CSV cell to a Decimal rounded to cents, or None if blank."""
    if pd.isna(value) or str(value).strip() == "":
        return None
    try:
        return Decimal(str(value)).quantize(Decimal("0.01"))
    except InvalidOperation as exc:
        raise ValueError(f"Non-numeric monetary value: {value!r}") from exc


def _load_one_file(path: Path) -> pd.DataFrame:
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
        df[col] = df[col].apply(_to_decimal)
    df["net_amount"] = df.apply(
        lambda row: (row["credit"] or Decimal("0")) - (row["debit"] or Decimal("0")),
        axis=1,
    )

    df["account"] = account
    df["source_file"] = path.name
    df["category"] = df["description"].apply(categorize)
    df["notes"] = ""

    return df[
        [
            "date", "account", "description", "category", "notes",
            "debit", "credit", "net_amount", "balance", "source_file",
        ]
    ]


def load_td_transactions(data_folder: str | Path) -> pd.DataFrame:
    """Load and combine all TD account CSV exports in a folder into one DataFrame.

    Each source file is a monthly, headerless TD export named "YYYY.MM_<account name>.csv"
    with columns (date, description, debit, credit, balance). Debit reduces the running
    balance and credit increases it; net_amount = credit - debit (Decimal, cents-rounded).
    Dates are parsed to pandas Timestamps (ISO 8601 or MM/DD/YYYY source format, detected
    per file); format as ISO 8601 strings at display/export time. category is a best-effort
    keyword-based guess (see categorizer.categorize) using the categories defined in
    CLAUDE.md — not authoritative, review before relying on it for reporting. notes is
    always blank on load — a free-text column for the user to fill in by hand later.

    Raises FileNotFoundError if the folder has no CSV files, and ValueError if a file's
    name or date column doesn't match the expected TD export format.
    """
    folder = Path(data_folder)
    csv_paths = sorted(folder.glob("*.csv"))
    if not csv_paths:
        raise FileNotFoundError(f"No CSV files found in {folder}")

    frames = [_load_one_file(path) for path in csv_paths]
    combined = pd.concat(frames, ignore_index=True)
    return combined.sort_values(["account", "date"]).reset_index(drop=True)
