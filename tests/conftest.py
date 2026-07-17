"""Shared transaction-row factories.

Every test dataset is built from these, so a schema change lands in one place instead of
being duplicated across test modules.
"""

from decimal import Decimal

import pandas as pd
import pytest

from budget.schema import AUTO, DATASET_COLUMNS, assign_ids


def _make_row(description, category="Misc", *, debit=None, credit=None,
              date="2026-01-05", account="credit", notes="",
              source_file="2026.01_credit.csv", category_source=AUTO, id=None,
              exclude_trend=False):
    """Build one transaction row as a dict covering DATASET_COLUMNS.

    debit/credit are given as strings (or None) and converted to Decimal, matching what
    the loader produces. Amounts default to None so a row is a debit or a credit, never both.
    id defaults to None and is filled in by make_df, so tests get real hashes for free.
    """
    return {
        "id": id,
        "date": pd.Timestamp(date),
        "account": account,
        "description": description,
        "category": category,
        "category_source": category_source,
        "notes": notes,
        "exclude_trend": exclude_trend,
        "debit": Decimal(debit) if debit is not None else None,
        "credit": Decimal(credit) if credit is not None else None,
        "net_amount": Decimal("0"),
        "balance": Decimal("0"),
        "source_file": source_file,
    }


def _make_df(rows):
    """Build a DataFrame from make_row dicts, with dtypes matching a real load.

    Any row without an explicit id gets a real one from assign_ids. Handles the empty case:
    an empty frame still carries every column and a datetime-typed date, so code that does
    df["date"].dt.* doesn't blow up on it.
    """
    if not rows:
        empty = pd.DataFrame({c: [] for c in DATASET_COLUMNS})
        empty["date"] = pd.to_datetime(empty["date"])
        empty["exclude_trend"] = empty["exclude_trend"].astype(bool)
        return empty
    df = pd.DataFrame(rows)[list(DATASET_COLUMNS)]
    df["id"] = df["id"].where(df["id"].notna(), assign_ids(df)["id"])
    return df


@pytest.fixture
def make_row():
    """Factory for a single transaction row dict."""
    return _make_row


@pytest.fixture
def make_df():
    """Factory building a transaction DataFrame from make_row dicts."""
    return _make_df
