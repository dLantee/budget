"""Matplotlib figure builders for the budget dashboard.

Every function takes the cleaned dataset (and maybe a month/year) and returns a
matplotlib Figure. No Streamlit here — the app renders these via st.pyplot.

colors / caps default to the config constants but the app injects the user's settings.
Color lookups fall back to FALLBACK_COLOR for any category present in the data but absent
from the current settings, so editing categories can never KeyError a chart.
"""

from decimal import Decimal

import matplotlib.pyplot as plt
import numpy as np

from budget.analysis import aggregations as agg
from budget.config import CATEGORY_CAPS, CATEGORY_COLORS, FALLBACK_COLOR, STATUS_COLORS, WARNING_THRESHOLD

_INK = "#0b0b0b"


def _month_slice(df, month):
    return df[df["date"].dt.to_period("M") == month]


def _colors_map(colors):
    return colors if colors is not None else CATEGORY_COLORS


def _caps_map(caps):
    return caps if caps is not None else CATEGORY_CAPS


def _color(colors, cat):
    return colors.get(cat, FALLBACK_COLOR)


def _dollar_autopct(values):
    total = sum(values)
    return lambda pct: f"${pct / 100 * total:,.0f}" if pct >= 5 else ""


def monthly_pie(df, month, colors=None) -> plt.Figure:
    """Pie of spending by category for a single month."""
    colors = _colors_map(colors)
    totals = agg.spending_by_category(_month_slice(df, month))
    totals = totals[[float(v) > 0 for v in totals.values]]
    fig, ax = plt.subplots(figsize=(3.5, 3.5))
    values = [float(v) for v in totals.values]
    ax.pie(
        values, colors=[_color(colors, c) for c in totals.index],
        autopct=_dollar_autopct(values), startangle=90, textprops={"color": _INK},
    )
    ax.set_title(str(month))
    return fig


def monthly_pie_grid(df, colors=None) -> plt.Figure:
    """One pie per month, in a grid (annual overview)."""
    colors = _colors_map(colors)
    months = agg.list_months(df)
    n_cols = min(3, len(months)) if months else 1
    n_rows = -(-len(months) // n_cols)  # ceil
    fig, axes = plt.subplots(n_rows, n_cols, figsize=(3 * n_cols, 3 * n_rows))
    axes = np.atleast_1d(axes).ravel()
    for ax, month in zip(axes, months):
        totals = agg.spending_by_category(_month_slice(df, month))
        totals = totals[[float(v) > 0 for v in totals.values]]
        values = [float(v) for v in totals.values]
        ax.pie(
            values, colors=[_color(colors, c) for c in totals.index],
            autopct=_dollar_autopct(values), startangle=90, textprops={"color": _INK},
        )
        ax.set_title(str(month))
    for ax in axes[len(months):]:
        ax.axis("off")
    fig.suptitle("Monthly Spending by Category", fontsize=14)
    fig.tight_layout(rect=[0, 0, 1, 0.97])
    return fig


def spending_vs_average_bar(df, selected_month, colors=None, caps=None) -> plt.Figure:
    """The selected month's spend per category (bars), with the completed-months
    average (diamond) and the category cap (red line) overlaid.

    The average is taken over all completed months — i.e. excluding only the last/
    current month, which is still in progress — so a partial month doesn't drag it
    down. All other months count, including the selected one. Categories without a cap
    simply get no red line.
    """
    colors, caps = _colors_map(colors), _caps_map(caps)
    last_month = agg.list_months(df)[-1]
    averages = agg.average_monthly_by_category(df, exclude_month=last_month)
    spend = agg.spending_by_category(_month_slice(df, selected_month))

    # universe = configured categories + any extra categories present in the data
    universe = list(colors.keys())
    for c in list(averages.index) + list(spend.index):
        if c not in universe:
            universe.append(c)
    averages = averages.reindex(universe, fill_value=Decimal("0"))
    spend = spend.reindex(universe, fill_value=Decimal("0"))
    order = list(spend.sort_values(ascending=False).index)

    fig, ax = plt.subplots(figsize=(6, 4))
    bars = ax.barh(order, [float(spend[c]) for c in order],
                   color=[_color(colors, c) for c in order], label=f"{selected_month} spend")
    ax.invert_yaxis()
    ax.set_xlabel("Spend ($)")
    for bar, cat in zip(bars, order):
        ax.text(bar.get_width(), bar.get_y() + bar.get_height() / 2,
                f" ${float(spend[cat]):,.0f}", va="center", fontsize=8)
    ax.scatter(
        [float(averages[c]) for c in order], order,
        marker="D", color=_INK, s=40, zorder=3, label="Average",
    )
    capped = [c for c in order if c in caps]
    ax.scatter(
        [float(caps[c]) for c in capped], capped,
        marker="|", color="#d03b3b", s=200, linewidths=2, zorder=4, label="Cap",
    )
    ax.set_title(f"{selected_month} spend vs average (excl. {last_month}) & cap")
    ax.legend(loc="lower right")
    fig.tight_layout()
    return fig


def cap_status_bar(df, month, caps=None) -> plt.Figure:
    """Current-month spend vs. per-category caps, colored by status (ok/warning/over)."""
    caps = _caps_map(caps)
    capped = list(caps.keys())
    current = (
        agg.spending_by_category(_month_slice(df, month))
        .reindex(capped, fill_value=Decimal("0"))
    )
    statuses = []
    for cat in capped:
        cap, amount = caps[cat], current[cat]
        if amount >= cap:
            statuses.append("exceeded")
        elif amount >= WARNING_THRESHOLD * cap:
            statuses.append("warning")
        else:
            statuses.append("ok")

    fig, ax = plt.subplots(figsize=(6, 4))
    ax.barh(capped, [float(current[c]) for c in capped], color=[STATUS_COLORS[s] for s in statuses])
    ax.invert_yaxis()
    ax.set_xlabel("Current month spend ($)")
    for cat, status in zip(capped, statuses):
        amount, cap = current[cat], caps[cat]
        detail = f"OVER by ${float(amount - cap):,.0f}" if status == "exceeded" else f"{float(amount / cap) * 100:.0f}% of cap"
        ax.text(float(amount), capped.index(cat), f" ${float(amount):,.0f} ({detail})", va="center")
    ax.scatter(
        [float(caps[c]) for c in capped], capped,
        marker="|", color=_INK, s=400, linewidths=2, zorder=3,
    )
    ax.set_title(f"Current Month Spending vs. Category Caps ({month})")
    fig.tight_layout()
    return fig


def category_month_lines(df, colors=None, categories=None) -> plt.Figure:
    """Line chart of monthly spend per category; one line per category, months on x.

    Each category also gets a dashed horizontal line at its average monthly spend over
    completed months (excluding the last/current in-progress month). Pass ``categories``
    (a list of names) to plot only that subset.
    """
    colors = _colors_map(colors)
    pivot = agg.category_month_pivot(df)
    if categories is not None:
        pivot = pivot.loc[[c for c in pivot.index if c in categories]]
    months = list(pivot.columns)
    x = range(len(months))

    all_months = agg.list_months(df)
    last_month = all_months[-1] if all_months else None
    averages = agg.average_monthly_by_category(df, exclude_month=last_month)

    fig, ax = plt.subplots(figsize=(6, 4))
    for cat, row in pivot.iterrows():
        color = _color(colors, cat)
        ax.plot(x, [float(v) for v in row.values], marker="o", markersize=4, color=color, label=cat)
        if cat in averages.index:
            ax.axhline(float(averages[cat]), color=color, linestyle="--", linewidth=1, alpha=0.6)
    ax.set_xticks(list(x))
    ax.set_xticklabels([m.strftime("%b") for m in months])
    ax.set_ylabel("Spend ($)")
    excl = f" (dashed = avg, excl. {last_month.strftime('%b')})" if last_month is not None else ""
    ax.set_title(f"Monthly spend by category{excl}")
    ax.legend(loc="center left", bbox_to_anchor=(1.0, 0.5), fontsize=7)
    fig.subplots_adjust(right=0.75)  # reserve room for the outside legend (st.pyplot won't clip)
    return fig


def category_over_year_bar(df, year, colors=None) -> plt.Figure:
    """Total spend per category over the year (bars) with a marker for that
    category's average monthly spend."""
    colors = _colors_map(colors)
    year_df = df[df["date"].dt.year == year]
    totals = agg.spending_by_category(year_df)
    n_months = max(len(agg.list_months(year_df)), 1)
    averages = totals / n_months

    fig, ax = plt.subplots(figsize=(6, 4))
    bars = ax.barh(totals.index, [float(v) for v in totals.values],
                   color=[_color(colors, c) for c in totals.index], label="Year total")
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
