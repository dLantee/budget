"""Money aggregations over the cleaned transaction dataset.

All currency math stays in Decimal; callers convert to float only at the chart edge.

Definitions (confirmed with the user):
    spending    = debit rows (money out) excluding the Ignore category
    income      = credit rows (money in) excluding the Ignore category
    net savings = total income - total spending
Note: "spending" includes the Savings category (transfers to savings still leave the
account), so net savings treats those as outflow.
"""

from decimal import Decimal

import pandas as pd


def _sum_decimal(series: pd.Series) -> Decimal:
    """Sum a Series of Decimal/None as an exact Decimal."""
    return sum((v for v in series if v is not None), Decimal("0"))


def add_month(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy with a derived 'month' (pandas Period[M]) column."""
    out = df.copy()
    out["month"] = out["date"].dt.to_period("M")
    return out


def list_months(df: pd.DataFrame) -> list:
    """Sorted unique calendar months (Period[M]) present in the data."""
    return sorted(df["date"].dt.to_period("M").unique())


def spending(df: pd.DataFrame) -> pd.DataFrame:
    """Spending rows: money out (debit) excluding the Ignore category."""
    return df[df["debit"].notna() & (df["category"] != "Ignore")]


def income(df: pd.DataFrame) -> pd.DataFrame:
    """Income rows: money in (credit) excluding the Ignore category."""
    return df[df["credit"].notna() & (df["category"] != "Ignore")]


def total_spending(df: pd.DataFrame) -> Decimal:
    """Total spending amount (Decimal)."""
    return _sum_decimal(spending(df)["debit"])


def total_income(df: pd.DataFrame) -> Decimal:
    """Total income amount (Decimal)."""
    return _sum_decimal(income(df)["credit"])


def net_savings(df: pd.DataFrame) -> Decimal:
    """Net savings = total income - total spending (Decimal)."""
    return total_income(df) - total_spending(df)


def spending_by_category(df: pd.DataFrame) -> pd.Series:
    """Total spend per category (Decimal), spending rows only, descending."""
    return (
        spending(df).groupby("category")["debit"].apply(_sum_decimal).sort_values(ascending=False)
    )


def category_month_pivot(df: pd.DataFrame) -> pd.DataFrame:
    """Category (rows) x month (cols) matrix of total spend (Decimal), zero-filled."""
    monthly = add_month(spending(df))
    grouped = monthly.groupby(["category", "month"])["debit"].apply(_sum_decimal)
    return grouped.unstack(fill_value=Decimal("0"))


def average_monthly_by_category(df: pd.DataFrame, exclude_month=None) -> pd.Series:
    """Average monthly spend per category over the months present.

    If exclude_month is given (e.g. the in-progress current month), that month is left
    out of both the totals and the divisor, so a partial month doesn't drag the average
    down. Returns an empty Series if no months remain.
    """
    monthly = add_month(spending(df))
    months = sorted(monthly["month"].unique())
    if exclude_month is not None:
        months = [m for m in months if m != exclude_month]
    if not months:
        return pd.Series(dtype=object)
    totals = monthly[monthly["month"].isin(months)].groupby("category")["debit"].apply(_sum_decimal)
    return totals / len(months)


def annual_totals(df: pd.DataFrame, year: int) -> tuple[Decimal, Decimal, Decimal]:
    """(total_income, total_spending, net_savings) for a single calendar year."""
    year_df = df[df["date"].dt.year == year]
    inc = total_income(year_df)
    spend = total_spending(year_df)
    return inc, spend, inc - spend
