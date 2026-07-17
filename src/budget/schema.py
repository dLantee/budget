"""The canonical transaction dataset schema and stable row identity.

One definition of the column set, shared by the loader, the store and the tests, so a
schema change lands in a single place.
"""

import hashlib

import pandas as pd

ID_LENGTH = 12

DATASET_COLUMNS = (
    "id",
    "date",
    "account",
    "description",
    "category",
    "category_source",
    "notes",
    "exclude_trend",
    "debit",
    "credit",
    "net_amount",
    "balance",
    "source_file",
)
"""Columns of the analysis-ready transaction DataFrame, in display order.

date is a Timestamp (ISO 8601 on disk); debit/credit/net_amount/balance are Decimal|None;
exclude_trend is bool; the rest are str. `month` is derived on demand by
aggregations.add_month and is not stored.
"""

OVERLAY_COLUMNS = ("id", "category", "category_source", "notes", "exclude_trend")
"""Columns persisted to the edited/ overlay -- only what the user can actually change.

Everything else is rebuilt from raw on each load, so the overlay stays small and a bad
write can cost edits but never the dataset.
"""

AUTO, MANUAL = "auto", "manual"
"""Values of `category_source`.

auto: the category came from the keyword rules (or reversal marking) and regeneration is
free to recompute it. manual: the user set it by hand, so regeneration must leave it alone.
"""


def _key_part(value) -> str:
    """Render one identity field, mapping None (a blank amount cell) to an empty string."""
    return "" if value is None else str(value)


def row_key(source_file: str, date, description: str, debit, credit, occurrence: int) -> str:
    """The pre-hash identity string for one transaction. See assign_ids for the rationale."""
    parts = [source_file, pd.Timestamp(date).strftime("%Y-%m-%d"), description,
             _key_part(debit), _key_part(credit), str(occurrence)]
    return "|".join(parts)


def assign_ids(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of df with a stable `id` column derived from each row's raw fields.

    Formula:
        id = sha1(source_file|date|description|debit|credit|occurrence)[:ID_LENGTH]
    where occurrence is the 0-based index among rows sharing the other five fields,
    counted in the frame's current row order.

    The id must survive recategorization, so `category` is excluded — including it would
    mint a new id every time a keyword rule changed and orphan the user's notes. `balance`
    is excluded because it is a *running* value: a bank restatement would shift it on every
    row and churn every id in the file. That leaves genuine duplicates (the same amount at
    the same merchant on the same day) indistinguishable, which the occurrence index breaks.

    Assumptions: df holds ONE raw file's rows in their native file order, before any concat
    or sort. The occurrence index is positional, so ids are only reproducible while that
    order is. Callers must not recompute ids downstream of a sort.
    """
    out = df.copy()
    if out.empty:
        out["id"] = pd.Series(dtype="object")
        return out

    key = (
        out["source_file"].astype(str) + "|"
        + out["date"].dt.strftime("%Y-%m-%d") + "|"
        + out["description"].astype(str) + "|"
        + out["debit"].map(_key_part) + "|"
        + out["credit"].map(_key_part)
    )
    occurrence = key.groupby(key).cumcount()
    out["id"] = [
        hashlib.sha1(f"{k}|{o}".encode("utf-8")).hexdigest()[:ID_LENGTH]
        for k, o in zip(key, occurrence)
    ]
    return out
