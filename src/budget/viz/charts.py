"""Matplotlib figure builders for the budget dashboard.

Every function takes the cleaned dataset (and maybe a month/year) and returns a
matplotlib Figure. No Streamlit here — the app renders these via st.pyplot.

colors / caps default to the config constants but the app injects the user's settings.
Color lookups fall back to FALLBACK_COLOR for any category present in the data but absent
from the current settings, so editing categories can never KeyError a chart.

`categories` selects which categories get their own series. The app passes the user's
`in_charts` selection, which by default omits Ignore, Savings and Utilities — the latter two
have their own summary tiles, so leaving them out is what makes the bars sum to the Spending
tile. It is a display choice: the underlying money math (aggregations.outflows) still counts
them.
"""

from decimal import Decimal

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import MultipleLocator

from budget.analysis import aggregations as agg
from budget.config import CATEGORY_CAPS, CATEGORY_COLORS, FALLBACK_COLOR, STATUS_COLORS

_INK = "#0b0b0b"
_TREND_COLOR = "#008300"       # green: typical trajectory from previous months
_PREDICTION_COLOR = "#2a78d6"  # blue: projected month-end
_CAP_COLOR = STATUS_COLORS["exceeded"]  # red: monthly cap

_GRID_COLOR = "#d9d9d9"
_GRID_STEP = 200      # dollars between sub-guide-lines
_GRID_MAX_LINES = 25  # past this the grid reads as fill, not guides


def _month_slice(df, month):
    return df[df["date"].dt.to_period("M") == month]


def _colors_map(colors):
    return colors if colors is not None else CATEGORY_COLORS


def _caps_map(caps):
    return caps if caps is not None else CATEGORY_CAPS


def _color(colors, cat):
    return colors.get(cat, FALLBACK_COLOR)


def _select(series, categories):
    """Restrict a category-indexed Series to `categories` (order preserved); None = keep all."""
    if categories is None:
        return series
    return series[[c for c in series.index if c in categories]]


def _money_gridlines(ax, axis="y"):
    """Draw light-gray guide lines every $200 along the money axis.

    The step doubles until at most _GRID_MAX_LINES fit, so a monthly chart gets true $200
    guides while a ~$60k annual chart doesn't dissolve into hundreds of lines. Doubling (not
    a 1/2/5 progression) keeps every line a multiple of $200, so the reading stays the same.

    Call AFTER plotting: it reads the axis limits, which aren't final until then.
    """
    lo, hi = ax.get_ylim() if axis == "y" else ax.get_xlim()
    span = abs(hi - lo)
    if not span or not np.isfinite(span):
        return
    step = _GRID_STEP
    while span / step > _GRID_MAX_LINES:
        step *= 2
    target = ax.yaxis if axis == "y" else ax.xaxis
    target.set_minor_locator(MultipleLocator(step))
    ax.grid(which="minor", axis=axis, color=_GRID_COLOR, linewidth=0.5)
    ax.set_axisbelow(True)  # guides behind the bars/lines, never over them


def spending_vs_average_bar(df, selected_month, colors=None, caps=None,
                            categories=None) -> plt.Figure:
    """The selected month's spend per category (bars), with the completed-months
    average (diamond) and the category cap (red line) overlaid.

    The average is taken over all completed months — i.e. excluding only the last/
    current month, which is still in progress — so a partial month doesn't drag it
    down. All other months count, including the selected one. Categories without a cap
    simply get no red line.
    """
    colors, caps = _colors_map(colors), _caps_map(caps)
    months = agg.list_months(df)
    # A filter can narrow the data to nothing; fall back rather than IndexError.
    last_month = months[-1] if months else selected_month
    averages = agg.average_monthly_by_category(df, exclude_month=last_month)
    spend = agg.spending_by_category(_month_slice(df, selected_month))

    if categories is not None:
        universe = list(categories)
    else:
        # configured categories + any extra categories present in the data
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
        marker="|", color=_CAP_COLOR, s=200, linewidths=2, zorder=4, label="Cap",
    )
    ax.set_title(f"{selected_month} spend vs average (excl. {last_month}) & cap")
    ax.legend(loc="lower right")
    _money_gridlines(ax, axis="x")  # horizontal bars: money runs along x
    fig.tight_layout()
    return fig


def category_month_lines(df, colors=None, categories=None, caps=None) -> plt.Figure:
    """Line chart of monthly spend per category; one line per category, months on x.

    Each category also gets a dashed horizontal line at its average monthly spend over
    completed months (excluding the last/current in-progress month), and — where a cap is
    set — a red dotted line at the cap. Pass ``categories`` (a list of names) to plot only
    that subset; with many categories selected the horizontal lines stack up, so this reads
    best a few at a time.
    """
    colors, caps = _colors_map(colors), _caps_map(caps)
    pivot = agg.category_month_pivot(df)
    if categories is not None:
        pivot = pivot.loc[[c for c in pivot.index if c in categories]]
    months = list(pivot.columns)
    x = range(len(months))

    all_months = agg.list_months(df)
    last_month = all_months[-1] if all_months else None
    averages = agg.average_monthly_by_category(df, exclude_month=last_month)

    fig, ax = plt.subplots(figsize=(6, 4))
    cap_labelled = False
    for cat, row in pivot.iterrows():
        color = _color(colors, cat)
        ax.plot(x, [float(v) for v in row.values], marker="o", markersize=4, color=color, label=cat)
        if cat in averages.index:
            ax.axhline(float(averages[cat]), color=color, linestyle="--", linewidth=1, alpha=0.6)
        if cat in caps:
            # One legend entry however many caps are drawn, or it swamps the category names.
            ax.axhline(float(caps[cat]), color=_CAP_COLOR, linestyle=":", linewidth=1.2,
                       alpha=0.9, label=None if cap_labelled else "Cap")
            cap_labelled = True
    ax.set_xticks(list(x))
    ax.set_xticklabels([m.strftime("%b") for m in months])
    ax.set_ylabel("Spend ($)")
    excl = f" (dashed = avg, excl. {last_month.strftime('%b')})" if last_month is not None else ""
    ax.set_title(f"Monthly spend by category{excl}")
    ax.legend(loc="center left", bbox_to_anchor=(1.0, 0.5), fontsize=7)
    _money_gridlines(ax, axis="y")
    fig.subplots_adjust(right=0.75)  # reserve room for the outside legend (st.pyplot won't clip)
    return fig


def _trend_spline(days, values):
    """Smooth the (days, values) trend points with a cubic B-spline.

    Returns (xs, ys) sampled finely for a smooth curve, or None if scipy is unavailable
    or there are too few points (a cubic spline needs at least 4). Callers plot the raw
    line in that case. Pure presentation smoothing — not money math.
    """
    if len(days) < 4:
        return None
    try:
        from scipy.interpolate import make_interp_spline
    except ImportError:
        return None
    spline = make_interp_spline(days, values, k=3)
    xs = np.linspace(min(days), max(days), 200)
    return xs, spline(xs)


def monthly_progress(df, category, month, colors=None, caps=None,
                     show_trend=True, show_cap=True, show_prediction=True) -> plt.Figure:
    """Current-month progress for one category: cumulative spend (day 1..end of month).

    Plots the month-to-date cumulative spend (category color) up to the as-of day — the
    latest day with any activity in that month — with three optional overlays:
      * trend (green): the per-day average cumulative curve across all months (see
        aggregations.average_daily_cumulative), spline-smoothed;
      * cap (red): the category's monthly cap as a horizontal line;
      * prediction (blue, dashed): month-end projection scaling the trend shape to the
        current position (see aggregations.projected_cumulative).
    The trend/prediction need at least two months of data; with a single month they would just
    retrace the actual line, so they are skipped.
    """
    colors, caps = _colors_map(colors), _caps_map(caps)
    color = _color(colors, category)
    days_in_month = month.days_in_month
    has_baseline = len(agg.list_months(df)) >= 2

    month_days = _month_slice(df, month)["date"].dt.day
    as_of_day = int(month_days.max()) if len(month_days) else days_in_month

    actual = agg.daily_cumulative_spend(df, category, month, through_day=as_of_day)
    # The trend is a fixed "typical month" reference over the full day-of-month domain — it
    # must not depend on which month is selected, so it is computed at the default full length.
    trend = agg.average_daily_cumulative(df, category) if has_baseline else None
    has_trend = trend is not None and not trend.empty

    fig, ax = plt.subplots(figsize=(6, 4))
    ax.plot(list(actual.index), [float(v) for v in actual.values],
            marker="o", markersize=3, color=color, label=f"{category} (actual)")

    if show_trend and has_trend:
        days = list(trend.index)
        values = [float(v) for v in trend.values]
        smoothed = _trend_spline(days, values)
        if smoothed is not None:
            ax.plot(smoothed[0], smoothed[1], color=_TREND_COLOR, linewidth=1.5, label="Trend")
        else:
            ax.plot(days, values, color=_TREND_COLOR, linewidth=1.5, label="Trend")

    if show_prediction and has_trend:
        # The projection is about the selected month, so cap it at that month's last day.
        pred = agg.projected_cumulative(actual, trend, as_of_day)
        pred = pred[pred.index <= days_in_month]
        if len(pred) >= 2:
            ax.plot(list(pred.index), [float(v) for v in pred.values],
                    color=_PREDICTION_COLOR, linestyle="--", linewidth=1.5, label="Prediction")

    if show_cap and category in caps:
        ax.axhline(float(caps[category]), color=_CAP_COLOR, linewidth=1.5, label="Cap")

    # Fixed 1..31 day-of-month axis so the trend reads as the same reference line every month.
    ax.set_xlim(1, 31)
    ax.set_xlabel("Day of month")
    ax.set_ylabel("Cumulative spend ($)")
    ax.set_title(f"{category} — {month} progress")
    ax.legend(loc="upper left", fontsize=8)
    _money_gridlines(ax, axis="y")
    fig.tight_layout()
    return fig


def category_over_year_bar(df, year, colors=None, caps=None, categories=None) -> plt.Figure:
    """Total spend per category over the year (bars) against the year's cap allowance.

    The red marker is that category's budget for the span shown: months x monthly cap, where
    months = the calendar months present in the year's data. A partial month still allows a
    full month's cap, so early in a month the marker sits ahead of the bar by design.
    Categories with no cap set get no marker rather than a zero one.
    """
    colors, caps = _colors_map(colors), _caps_map(caps)
    year_df = df[df["date"].dt.year == year]
    totals = _select(agg.spending_by_category(year_df), categories)
    n_months = max(len(agg.list_months(year_df)), 1)

    fig, ax = plt.subplots(figsize=(6, 4))
    bars = ax.barh(totals.index, [float(v) for v in totals.values],
                   color=[_color(colors, c) for c in totals.index], label="Year total")
    ax.invert_yaxis()
    ax.set_xlabel("Total spend for the year ($)")
    for bar, value in zip(bars, totals.values):
        ax.text(bar.get_width(), bar.get_y() + bar.get_height() / 2,
                f" ${float(value):,.0f}", va="center")
    capped = [c for c in totals.index if c in caps]
    if capped:
        ax.scatter(
            [float(caps[c]) * n_months for c in capped], capped,
            marker="|", color=_CAP_COLOR, s=400, linewidths=2, zorder=3,
            label=f"Cap x {n_months} month{'s' if n_months != 1 else ''}",
        )
    ax.set_title(f"Spending by Category — {year}")
    ax.legend(loc="lower right")
    _money_gridlines(ax, axis="x")  # horizontal bars: money runs along x
    fig.tight_layout()
    return fig
