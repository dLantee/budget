"""Row filtering for the review table and the charts it drives.

Pure: the UI collects FilterSpecs from widgets, this decides which rows they select. The
filtered result is the single source of truth for the table, the summary tiles and every
Details chart, so this logic is worth testing on its own.
"""

from typing import NamedTuple

import pandas as pd

from budget.config import IGNORE_CATEGORY

CATEGORY, DATE, ACCOUNT, DESCRIPTION, NOTES = (
    "Category", "Date", "Account", "Description", "Notes",
)
FILTER_FIELDS = (CATEGORY, DATE, ACCOUNT, DESCRIPTION, NOTES)

_TEXT_COLUMNS = {DESCRIPTION: "description", NOTES: "notes"}
_LIST_COLUMNS = {CATEGORY: "category", ACCOUNT: "account"}


class FilterSpec(NamedTuple):
    """One filter row. Only the fields relevant to `field` are read.

    An unset spec (no values, no text, no bounds) constrains nothing, so a freshly added
    filter row shows everything until the user fills it in.
    """

    field: str
    values: tuple = ()          # Category / Account: match any of these
    text: str = ""              # Description / Notes: case-insensitive substring
    start: object = None        # Date: inclusive lower bound (datetime.date), None = open
    end: object = None          # Date: inclusive upper bound (datetime.date), None = open


def _spec_mask(df: pd.DataFrame, spec: FilterSpec) -> pd.Series:
    """Boolean mask for a single spec; all-True when the spec is unset."""
    if spec.field in _LIST_COLUMNS:
        if not spec.values:
            return pd.Series(True, index=df.index)
        return df[_LIST_COLUMNS[spec.field]].isin(list(spec.values))

    if spec.field in _TEXT_COLUMNS:
        if not spec.text:
            return pd.Series(True, index=df.index)
        # regex=False: a description filter is a literal substring, so "SQ *" can't blow up.
        return df[_TEXT_COLUMNS[spec.field]].str.contains(
            spec.text, case=False, na=False, regex=False)

    if spec.field == DATE:
        mask = pd.Series(True, index=df.index)
        dates = df["date"].dt.date
        if spec.start is not None:
            mask &= dates >= spec.start
        if spec.end is not None:
            mask &= dates <= spec.end
        return mask

    raise ValueError(f"Unknown filter field: {spec.field!r}")


def apply_filters(df: pd.DataFrame, specs=(), include_ignore: bool = False) -> pd.Series:
    """Return a boolean mask over df.index of the rows matching every spec.

    Specs AND together, so each added filter row narrows the result further.

    include_ignore is a view toggle, not a user filter: Ignore rows are bank-internal noise
    that the totals exclude anyway, so they are hidden unless explicitly asked for. Keeping
    it separate from `specs` is what lets the user audit what the rules swept up (including
    reversal pairs) without giving the filter builder a "not in" operator.
    """
    mask = pd.Series(True, index=df.index)
    if not include_ignore:
        mask &= df["category"] != IGNORE_CATEGORY
    for spec in specs:
        mask &= _spec_mask(df, spec)
    return mask
