"""Money aggregations over the cleaned transaction dataset.

All currency math stays in Decimal; callers convert to float only at the chart edge.

Definitions (confirmed with the user):
    outflows  = debit rows, PLUS manually-recategorized credit rows netted against them
                (e.g. a friend's reimbursement filed under the category it covers) --
                excluding the Ignore category
    income    = credit rows (money in) excluding the Ignore category and any netting
                credits already counted in outflows -- never both, or leftover double-counts
    savings   = outflow rows in the Savings category (allocated on purpose)
    utilities = outflow rows in the Utilities category (a fixed bill)
    spending  = outflows - savings - utilities, i.e. DISCRETIONARY money out
    leftover  = income - spending - utilities - savings

A credit only nets against a category if the user put it there by hand (category_source
== manual). Auto-categorized credits -- payroll, e-transfers, card payments, all normally
landing in Misc -- are never netted; only a deliberate recategorization counts as "this
money reimburses that spend."

Outflows is partitioned into spending / utilities / savings, so the identity
``leftover == income - outflows`` always holds: splitting the tiles moves money between
them but never creates or loses any.

The split matters because ``spending`` is the headline metric while ``outflows`` is what
the per-category views (charts, pivot, averages, daily curves) run on -- hiding Savings
and Utilities from a chart is a display choice (the `in_charts` setting), not a money one.

A row flagged `exclude_trend` (a one-off windfall or expense, e.g. a tax refund) counts
everywhere above -- totals(), outflows(), income() all still see it -- but is dropped from
the two functions that compute a multi-month baseline (average_monthly_by_category,
average_daily_cumulative), so it doesn't skew "what's a typical month" without hiding the
money itself.
"""

from decimal import Decimal
from typing import NamedTuple

import pandas as pd

from budget.config import (
    IGNORE_CATEGORY,
    NON_DISCRETIONARY_CATEGORIES,
    SAVINGS_CATEGORY,
    UTILITIES_CATEGORY,
)
from budget.schema import MANUAL


class Totals(NamedTuple):
    """The five headline figures for a slice of the dataset. All Decimal."""

    income: Decimal
    spending: Decimal
    utilities: Decimal
    savings: Decimal
    leftover: Decimal


def _sum_decimal(series: pd.Series) -> Decimal:
    """Sum a Series of Decimal/None as an exact Decimal."""
    return sum((v for v in series if v is not None), Decimal("0"))


def _money_out(df: pd.DataFrame) -> pd.Series:
    """Row-level money out (Decimal): the debit, minus a netting credit if there is one."""
    return df["debit"].fillna(Decimal("0")) - df["credit"].fillna(Decimal("0"))


def add_month(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy with a derived 'month' (pandas Period[M]) column."""
    out = df.copy()
    out["month"] = out["date"].dt.to_period("M")
    return out


def list_months(df: pd.DataFrame) -> list:
    """Sorted unique calendar months (Period[M]) present in the data."""
    return sorted(df["date"].dt.to_period("M").unique())


def outflows(df: pd.DataFrame) -> pd.DataFrame:
    """All money-out rows: debit rows, plus manually-recategorized credits that net against
    them, excluding the Ignore category.

    The basis for every per-category view. Includes Savings and Utilities -- they are real
    money that left the account, and dropping them here would silently delete them from the
    category charts and the pivot. A credit only counts here if the user filed it under a
    category by hand (category_source == manual) -- see the module docstring.
    """
    is_debit = df["debit"].notna()
    is_netting_credit = df["credit"].notna() & (df["category_source"] == MANUAL)
    return df[(is_debit | is_netting_credit) & (df["category"] != IGNORE_CATEGORY)]


def spending(df: pd.DataFrame) -> pd.DataFrame:
    """Discretionary spending rows: outflows excluding Savings and Utilities.

    Savings is allocated on purpose and Utilities is a fixed bill; both get their own tile,
    so counting them here would double-count them against Leftover.
    """
    rows = outflows(df)
    return rows[~rows["category"].isin(NON_DISCRETIONARY_CATEGORIES)]


def income(df: pd.DataFrame) -> pd.DataFrame:
    """Income rows: money in (credit) excluding the Ignore category and any netting credit
    already counted in outflows() -- see the module docstring.
    """
    is_netting_credit = df["category_source"] == MANUAL
    return df[df["credit"].notna() & (df["category"] != IGNORE_CATEGORY) & ~is_netting_credit]


def _category_outflow(df: pd.DataFrame, category: str) -> Decimal:
    """Total money out for one category (Decimal), net of any reimbursement filed there."""
    rows = outflows(df)
    return _sum_decimal(_money_out(rows[rows["category"] == category]))


def total_outflows(df: pd.DataFrame) -> Decimal:
    """Total money out excluding Ignore (Decimal) = spending + utilities + savings."""
    return _sum_decimal(_money_out(outflows(df)))


def total_spending(df: pd.DataFrame) -> Decimal:
    """Total discretionary spending (Decimal)."""
    return _sum_decimal(_money_out(spending(df)))


def total_income(df: pd.DataFrame) -> Decimal:
    """Total income amount (Decimal)."""
    return _sum_decimal(income(df)["credit"])


def savings_total(df: pd.DataFrame) -> Decimal:
    """Total allocated to savings (Decimal): debit rows in the Savings category, net of any
    manually-recategorized withdrawal credit filed there.

    An auto-categorized withdrawal (there are none in the real data today) still counts as
    plain income rather than negative savings -- only a deliberate manual recategorization
    nets it against this total.
    """
    return _category_outflow(df, SAVINGS_CATEGORY)


def utilities_total(df: pd.DataFrame) -> Decimal:
    """Total fixed utility bills (Decimal): debit rows in the Utilities category."""
    return _category_outflow(df, UTILITIES_CATEGORY)


def leftover(df: pd.DataFrame) -> Decimal:
    """Leftover = income - spending - utilities - savings (Decimal).

    Equivalently income - outflows, since those three partition outflows.
    """
    return total_income(df) - total_spending(df) - utilities_total(df) - savings_total(df)


def totals(df: pd.DataFrame) -> Totals:
    """The five headline figures for whatever slice is passed in."""
    return Totals(
        income=total_income(df),
        spending=total_spending(df),
        utilities=utilities_total(df),
        savings=savings_total(df),
        leftover=leftover(df),
    )


def spending_by_category(df: pd.DataFrame) -> pd.Series:
    """Total money out per category (Decimal), net of any reimbursement credits, descending.

    Runs on outflows, so Savings and Utilities appear here; callers choose what to display.
    """
    rows = outflows(df)
    return (
        _money_out(rows).groupby(rows["category"]).apply(_sum_decimal).sort_values(ascending=False)
    )


def category_month_pivot(df: pd.DataFrame) -> pd.DataFrame:
    """Category (rows) x month (cols) matrix of total money out (Decimal), net of any
    reimbursement credits, zero-filled.

    Runs on outflows, so every category the money went to is represented.
    """
    monthly = add_month(outflows(df))
    grouped = _money_out(monthly).groupby([monthly["category"], monthly["month"]]).apply(_sum_decimal)
    return grouped.unstack(fill_value=Decimal("0"))


def average_monthly_by_category(df: pd.DataFrame, exclude_month=None) -> pd.Series:
    """Average monthly money out per category over the months present, net of any
    reimbursement credits.

    Rows flagged exclude_trend (a one-off windfall or expense) are dropped first, so they
    still land correctly in that month's/year's totals() elsewhere but don't skew this
    average -- see the module docstring.

    If exclude_month is given (e.g. the in-progress current month), that month is left
    out of both the totals and the divisor, so a partial month doesn't drag the average
    down. Returns an empty Series if no months remain.
    """
    monthly = add_month(outflows(df[~df["exclude_trend"]]))
    months = sorted(monthly["month"].unique())
    if exclude_month is not None:
        months = [m for m in months if m != exclude_month]
    if not months:
        return pd.Series(dtype=object)
    subset = monthly[monthly["month"].isin(months)]
    totals = _money_out(subset).groupby(subset["category"]).apply(_sum_decimal)
    return totals / len(months)


def daily_cumulative_spend(df: pd.DataFrame, category: str, month, through_day: int | None = None) -> pd.Series:
    """Cumulative spend for one category within one month, by day-of-month.

    Formula: running total of that category's daily net-money-out sums over days 1..N, where
    N = through_day (if given) else the month's calendar length. Days with no spend hold
    the previous cumulative value, so the series is non-decreasing. Values are Decimal.

    Assumptions: outflows() rules apply (debit rows, net of reimbursement credits, excluding
    Ignore), so any category -- including Savings and Utilities -- can be charted; ``month``
    is a pandas Period[M]; ``through_day`` lets callers cut the curve at the as-of day.
    """
    n_days = through_day if through_day is not None else month.days_in_month
    days = range(1, n_days + 1)
    rows = outflows(df[df["date"].dt.to_period("M") == month])
    rows = rows[rows["category"] == category]
    per_day = _money_out(rows).groupby(rows["date"].dt.day).apply(_sum_decimal)
    cumulative, running = {}, Decimal("0")
    for day in days:
        running += per_day.get(day, Decimal("0"))
        cumulative[day] = running
    return pd.Series(cumulative, dtype=object)


def average_daily_cumulative(df: pd.DataFrame, category: str, length: int = 31) -> pd.Series:
    """Per-day average cumulative-spend trajectory for a category over all months in the data.

    Formula: trend[day N] = mean over the months that have data at day N of that month's
    cumulative spend at day N. The average uses only the data that exists for each day, so the
    divisor is the count of contributing months for that day (not a fixed total):
      * a completed month has data on every calendar day it owns — its cumulative holds at the
        month total after its last spend, and it contributes through its own month-end (a
        28-day month contributes to days 1..28 only);
      * the in-progress (latest) month has data only up to its as-of day (max transaction day)
        and contributes to days 1..as_of, never to future days.
    Every month participates, including the observed one. Indexed by day 1..length (days no
    month reaches are omitted), Decimal; not necessarily monotonic. Empty Series if no month.

    Rows flagged exclude_trend are dropped before any of this runs -- a one-off windfall or
    expense still shows up correctly in the "actual" curve (daily_cumulative_spend, called
    directly on the un-filtered data) but is kept out of the baseline it's compared against.
    """
    trend_df = df[~df["exclude_trend"]]
    months = list_months(trend_df)
    if not months:
        return pd.Series(dtype=object)
    in_progress = months[-1]
    ip_days = trend_df[trend_df["date"].dt.to_period("M") == in_progress]["date"].dt.day
    ip_as_of = int(ip_days.max()) if len(ip_days) else 0

    totals = {day: Decimal("0") for day in range(1, length + 1)}
    counts = {day: 0 for day in range(1, length + 1)}
    for m in months:
        horizon = ip_as_of if m == in_progress else m.days_in_month
        horizon = min(horizon, length)
        curve = daily_cumulative_spend(trend_df, category, m, through_day=horizon)
        for day in range(1, horizon + 1):
            totals[day] += curve[day]
            counts[day] += 1
    return pd.Series(
        {day: totals[day] / counts[day] for day in range(1, length + 1) if counts[day]},
        dtype=object,
    )


def projected_cumulative(actual: pd.Series, trend: pd.Series, as_of_day: int) -> pd.Series:
    """Project month-end cumulative spend by scaling the trend shape to the current position.

    Let A_t = actual[as_of_day], T_t = trend[as_of_day]. If T_t > 0, pace_ratio = A_t / T_t
    and predicted[d] = pace_ratio * trend[d] for d >= as_of_day (so predicted[as_of_day] == A_t
    and the remaining shape follows the trend scaled by how you're tracking so far). If T_t == 0,
    fall back to an additive shift predicted[d] = A_t + (trend[d] - T_t). Decimal throughout.

    Returns a Series indexed as_of_day..len(trend); empty if the trend is empty.
    """
    if trend.empty:
        return pd.Series(dtype=object)
    a_t, t_t = actual[as_of_day], trend[as_of_day]
    days = [d for d in trend.index if d >= as_of_day]
    if t_t > 0:
        ratio = a_t / t_t
        return pd.Series({d: ratio * trend[d] for d in days}, dtype=object)
    return pd.Series({d: a_t + (trend[d] - t_t) for d in days}, dtype=object)


def annual_totals(df: pd.DataFrame, year: int) -> Totals:
    """The five headline figures for a single calendar year."""
    return totals(df[df["date"].dt.year == year])
