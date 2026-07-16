"""Shared money helpers. All currency math uses Decimal (see CLAUDE.md)."""

from decimal import Decimal, InvalidOperation

import pandas as pd


def to_decimal(value) -> Decimal | None:
    """Convert a raw CSV cell to a Decimal rounded to cents, or None if blank.

    Raises ValueError on a non-blank, non-numeric value.
    """
    if pd.isna(value) or str(value).strip() == "":
        return None
    try:
        return Decimal(str(value)).quantize(Decimal("0.01"))
    except InvalidOperation as exc:
        raise ValueError(f"Non-numeric monetary value: {value!r}") from exc
