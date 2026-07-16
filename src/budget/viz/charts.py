"""Matplotlib figure builders for the budget dashboard.

Every function takes the cleaned dataset (and maybe a month/year) and returns a
matplotlib Figure. No Streamlit here — the app renders these via st.pyplot.
"""

from decimal import Decimal

import matplotlib.pyplot as plt
import numpy as np

from budget.analysis import aggregations as agg
from budget.config import CATEGORY_CAPS, CATEGORY_COLORS, STATUS_COLORS, WARNING_THRESHOLD

_INK = "#0b0b0b"


def _month_slice(df, month):
    return df[df["date"].dt.to_period("M") == month]


def _dollar_autopct(values):
    total = sum(values)
    return lambda pct: f"${pct / 100 * total:,.0f}" if pct >= 5 else ""


def monthly_pie(df, month) -> plt.Figure:
    """Pie of spending by category for a single month."""
    totals = agg.spending_by_category(_month_slice(df, month))
    totals = totals[[float(v) > 0 for v in totals.values]]
    fig, ax = plt.subplots(figsize=(5, 5))
    values = [float(v) for v in totals.values]
    colors = [CATEGORY_COLORS[c] for c in totals.index]
    ax.pie(
        values, colors=colors, autopct=_dollar_autopct(values),
        startangle=90, textprops={"color": _INK},
    )
    ax.set_title(str(month))
    return fig


def monthly_pie_grid(df) -> plt.Figure:
    """One pie per month, in a grid (annual overview)."""
    months = agg.list_months(df)
    n_cols = min(3, len(months)) if months else 1
    n_rows = -(-len(months) // n_cols)  # ceil
    fig, axes = plt.subplots(n_rows, n_cols, figsize=(5 * n_cols, 5 * n_rows))
    axes = np.atleast_1d(axes).ravel()
    for ax, month in zip(axes, months):
        totals = agg.spending_by_category(_month_slice(df, month))
        totals = totals[[float(v) > 0 for v in totals.values]]
        values = [float(v) for v in totals.values]
        colors = [CATEGORY_COLORS[c] for c in totals.index]
        ax.pie(
            values, colors=colors, autopct=_dollar_autopct(values),
            startangle=90, textprops={"color": _INK},
        )
        ax.set_title(str(month))
    for ax in axes[len(months):]:
        ax.axis("off")
    fig.suptitle("Monthly Spending by Category", fontsize=14)
    fig.tight_layout(rect=[0, 0, 1, 0.97])
    return fig


def average_vs_month_bar(df, selected_month) -> plt.Figure:
    """Average monthly spend per category (excluding the selected month) with a
    marker for the selected month's actual spend."""
    averages = (
        agg.average_monthly_by_category(df, exclude_month=selected_month)
        .reindex(CATEGORY_COLORS.keys(), fill_value=Decimal("0"))
        .sort_values(ascending=False)
    )
    current = (
        agg.spending_by_category(_month_slice(df, selected_month))
        .reindex(averages.index, fill_value=Decimal("0"))
    )

    fig, ax = plt.subplots(figsize=(8, 6))
    colors = [CATEGORY_COLORS[c] for c in averages.index]
    bars = ax.barh(averages.index, [float(v) for v in averages.values], color=colors, label="Average")
    ax.invert_yaxis()
    ax.set_xlabel("Average monthly spend ($)")
    for bar, value in zip(bars, averages.values):
        ax.text(bar.get_width(), bar.get_y() + bar.get_height() / 2, f" ${float(value):,.0f}", va="center")
    ax.scatter(
        [float(v) for v in current.values], averages.index,
        marker="D", color=_INK, s=60, zorder=3, label=f"{selected_month} spend",
    )
    ax.set_title(f"Average Monthly Spending by Category (excludes {selected_month})")
    ax.legend(loc="lower right")
    fig.tight_layout()
    return fig


def cap_status_bar(df, month) -> plt.Figure:
    """Current-month spend vs. per-category caps, colored by status (ok/warning/over)."""
    capped = list(CATEGORY_CAPS.keys())
    current = (
        agg.spending_by_category(_month_slice(df, month))
        .reindex(capped, fill_value=Decimal("0"))
    )
    statuses = []
    for cat in capped:
        cap, amount = CATEGORY_CAPS[cat], current[cat]
        if amount >= cap:
            statuses.append("exceeded")
        elif amount >= WARNING_THRESHOLD * cap:
            statuses.append("warning")
        else:
            statuses.append("ok")

    fig, ax = plt.subplots(figsize=(8, 6))
    colors = [STATUS_COLORS[s] for s in statuses]
    ax.barh(capped, [float(current[c]) for c in capped], color=colors)
    ax.invert_yaxis()
    ax.set_xlabel("Current month spend ($)")
    for cat, status in zip(capped, statuses):
        amount, cap = current[cat], CATEGORY_CAPS[cat]
        detail = f"OVER by ${float(amount - cap):,.0f}" if status == "exceeded" else f"{float(amount / cap) * 100:.0f}% of cap"
        ax.text(float(amount), capped.index(cat), f" ${float(amount):,.0f} ({detail})", va="center")
    ax.scatter(
        [float(CATEGORY_CAPS[c]) for c in capped], capped,
        marker="|", color=_INK, s=400, linewidths=2, zorder=3,
    )
    ax.set_title(f"Current Month Spending vs. Category Caps ({month})")
    fig.tight_layout()
    return fig


def category_over_year_bar(df, year) -> plt.Figure:
    """Total spend per category over the year (bars) with a marker for that
    category's average monthly spend."""
    year_df = df[df["date"].dt.year == year]
    totals = agg.spending_by_category(year_df)
    n_months = max(len(agg.list_months(year_df)), 1)
    averages = totals / n_months

    fig, ax = plt.subplots(figsize=(8, 6))
    colors = [CATEGORY_COLORS[c] for c in totals.index]
    bars = ax.barh(totals.index, [float(v) for v in totals.values], color=colors, label="Year total")
    ax.invert_yaxis()
    ax.set_xlabel("Total spend for the year ($)")
    for bar, value in zip(bars, totals.values):
        ax.text(bar.get_width(), bar.get_y() + bar.get_height() / 2, f" ${float(value):,.0f}", va="center")
    ax.scatter(
        [float(v) for v in averages.values], totals.index,
        marker="|", color=_INK, s=400, linewidths=2, zorder=3, label="Avg / month",
    )
    ax.set_title(f"Spending by Category — {year}")
    ax.legend(loc="lower right")
    fig.tight_layout()
    return fig
