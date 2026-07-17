"""Smoke tests: each figure builder returns a Figure without error on a small dataset."""

from decimal import Decimal

import matplotlib
import numpy as np
import pandas as pd
import pytest

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

from budget.viz import charts  # noqa: E402


@pytest.fixture(autouse=True)
def close_figures():
    """Builders return unclosed Figures; drop them so a full run doesn't hoard memory."""
    yield
    plt.close("all")


@pytest.fixture
def dataset(make_row, make_df):
    return make_df([
        make_row("COSTCO", "Grocery", debit="100.00", date="2026-01-05"),
        make_row("NETFLIX", "Entertainment", debit="20.00", date="2026-01-10"),
        make_row("FRESH ST", "Grocery", debit="50.00", date="2026-02-05"),
        make_row("PAYROLL", "Misc", credit="3000.00", date="2026-01-15"),
    ])


def test_builders_return_figures(dataset):
    feb = pd.Period("2026-02", "M")
    assert isinstance(charts.spending_vs_average_bar(dataset, feb), Figure)
    assert isinstance(charts.category_over_year_bar(dataset, 2026), Figure)
    assert isinstance(charts.category_month_lines(dataset), Figure)


def test_category_month_lines_filters_to_selected_categories(dataset):
    # spend categories: Grocery, Entertainment
    fig = charts.category_month_lines(dataset, categories=["Grocery"])
    solid = [ln for ln in fig.axes[0].lines if ln.get_linestyle() == "-"]
    assert [ln.get_label() for ln in solid] == ["Grocery"]


def test_builders_accept_custom_colors_and_caps(dataset):
    jan = pd.Period("2026-01", "M")
    colors = {"Grocery": "#111111", "Entertainment": "#222222", "Misc": "#333333"}
    caps = {"Grocery": Decimal("120")}
    assert isinstance(
        charts.spending_vs_average_bar(dataset, jan, colors=colors, caps=caps), Figure)
    assert isinstance(charts.category_month_lines(dataset, colors=colors, caps=caps), Figure)


# --- caps on the Annual charts ---

def test_category_month_lines_draws_a_cap_line(dataset):
    fig = charts.category_month_lines(dataset, caps={"Grocery": Decimal("120")})
    caps = [ln for ln in fig.axes[0].lines if ln.get_label() == "Cap"]
    assert len(caps) == 1
    assert caps[0].get_linestyle() == ":"          # dotted: distinct from the dashed average
    assert caps[0].get_ydata()[0] == 120


def test_category_month_lines_labels_the_cap_once(dataset):
    """Several caps must not crowd the category names out of the legend."""
    fig = charts.category_month_lines(
        dataset, caps={"Grocery": Decimal("120"), "Entertainment": Decimal("30")})
    assert [ln.get_label() for ln in fig.axes[0].lines].count("Cap") == 1


def test_category_month_lines_without_caps_draws_none(dataset):
    fig = charts.category_month_lines(dataset, caps={})
    assert "Cap" not in [ln.get_label() for ln in fig.axes[0].lines]


def test_category_over_year_bar_marks_months_times_cap(dataset):
    """The red marker is the year's allowance: 2 months of data x a $120 cap = $240."""
    fig = charts.category_over_year_bar(dataset, 2026, caps={"Grocery": Decimal("120")})
    marks = [c for c in fig.axes[0].collections if "Cap x" in str(c.get_label())]
    assert len(marks) == 1
    assert marks[0].get_offsets()[0][0] == 240   # 2 months present x 120
    assert marks[0].get_label() == "Cap x 2 months"


def test_category_over_year_bar_skips_uncapped_categories(dataset):
    """An uncapped category must get no marker rather than one at zero."""
    fig = charts.category_over_year_bar(dataset, 2026, caps={"Grocery": Decimal("120")})
    marks = [c for c in fig.axes[0].collections if "Cap x" in str(c.get_label())]
    assert len(marks[0].get_offsets()) == 1  # Grocery only, not Entertainment/Misc


def test_category_over_year_bar_without_caps_draws_no_marker(dataset):
    fig = charts.category_over_year_bar(dataset, 2026, caps={})
    assert not [c for c in fig.axes[0].collections if "Cap x" in str(c.get_label())]


# --- category selection ---

def test_charts_can_hide_categories(dataset):
    """in_charts: Savings/Utilities have their own tiles, so they're kept out of the bars."""
    feb = pd.Period("2026-02", "M")
    fig = charts.spending_vs_average_bar(dataset, feb, categories=["Grocery"])
    assert [t.get_text() for t in fig.axes[0].get_yticklabels()] == ["Grocery"]

    fig = charts.category_over_year_bar(dataset, 2026, categories=["Grocery"])
    assert [t.get_text() for t in fig.axes[0].get_yticklabels()] == ["Grocery"]


# --- $200 sub-guide-lines ---

def _minor_steps(ax, axis):
    """The gridline positions the locator actually produces.

    Deliberately not get_minorticklocs(): that hides any minor tick coinciding with a major
    one, which is most of them, so it can't show the real spacing.
    """
    locator = (ax.yaxis if axis == "y" else ax.xaxis).get_minor_locator()
    return np.diff(locator())


def test_money_gridlines_are_drawn_on_the_money_axis(dataset):
    """Horizontal bars put money on x; lines put it on y."""
    feb = pd.Period("2026-02", "M")
    bar = charts.spending_vs_average_bar(dataset, feb)
    assert len(_minor_steps(bar.axes[0], "x")) > 0

    lines = charts.category_month_lines(dataset)
    assert len(_minor_steps(lines.axes[0], "y")) > 0


def test_money_gridlines_step_200_on_a_monthly_scale(dataset):
    steps = _minor_steps(charts.category_month_lines(dataset).axes[0], "y")
    assert set(steps.round()) == {200}


def test_money_gridlines_stay_readable_on_a_large_scale(make_row, make_df):
    """A ~$60k axis must not sprout 300 lines; the step doubles, staying a multiple of 200."""
    big = make_df([make_row("BIG", "Grocery", debit="60000.00", date="2026-01-05")])
    ax = charts.category_month_lines(big, caps={}).axes[0]
    steps = _minor_steps(ax, "y")
    assert len(steps) <= 30
    assert round(steps[0]) % 200 == 0
    assert round(steps[0]) > 200  # stepped up rather than drawing 300 lines


@pytest.fixture
def progress_dataset(make_row, make_df):
    # Grocery has Jan + Feb history so trend/prediction can be computed for March
    return make_df([
        make_row("COSTCO", "Grocery", debit="100.00", date="2026-01-05"),
        make_row("SAFEWAY", "Grocery", debit="30.00", date="2026-01-10"),
        make_row("FRESH ST", "Grocery", debit="50.00", date="2026-02-05"),
        make_row("NO FRILLS", "Grocery", debit="25.00", date="2026-02-20"),
        make_row("SAVE ON", "Grocery", debit="40.00", date="2026-03-08"),
    ])


def test_monthly_progress_returns_figure_with_overlays(progress_dataset):
    march = pd.Period("2026-03", "M")
    caps = {"Grocery": Decimal("120")}
    fig = charts.monthly_progress(progress_dataset, "Grocery", march, caps=caps)
    labels = [ln.get_label() for ln in fig.axes[0].lines]
    assert "Trend" in labels
    assert "Prediction" in labels
    assert isinstance(fig, Figure)


def test_monthly_progress_no_history_shows_only_actual(make_row, make_df):
    # Only the in-progress month exists -> it's excluded, leaving no trend baseline.
    df = make_df([make_row("COSTCO", "Grocery", debit="100.00", date="2026-01-05")])
    jan = pd.Period("2026-01", "M")
    fig = charts.monthly_progress(df, "Grocery", jan, caps={})  # caps={} isolates overlays
    labels = [ln.get_label() for ln in fig.axes[0].lines]
    assert labels == ["Grocery (actual)"]


def test_monthly_progress_toggles_off(progress_dataset):
    march = pd.Period("2026-03", "M")
    caps = {"Grocery": Decimal("120")}
    fig = charts.monthly_progress(progress_dataset, "Grocery", march, caps=caps,
                                  show_trend=False, show_cap=False, show_prediction=False)
    labels = [ln.get_label() for ln in fig.axes[0].lines]
    assert labels == ["Grocery (actual)"]


def test_unknown_category_uses_fallback_not_keyerror(make_row, make_df):
    # a category absent from the supplied colors must not raise
    df = make_df([
        make_row("MYSTERY SHOP", "Health", debit="42.00", date="2026-01-05"),
        make_row("COSTCO", "Grocery", debit="100.00", date="2026-01-06"),
    ])
    colors = {"Grocery": "#111111"}  # no "Health"
    jan = pd.Period("2026-01", "M")
    assert isinstance(charts.spending_vs_average_bar(df, jan, colors=colors), Figure)
    assert isinstance(charts.category_over_year_bar(df, 2026, colors=colors), Figure)
    assert isinstance(charts.category_month_lines(df, colors=colors), Figure)


def test_charts_survive_an_empty_filter_result(make_df):
    """A filter can narrow the data to nothing; charts must not IndexError on it."""
    empty = make_df([])
    jan = pd.Period("2026-01", "M")
    assert isinstance(charts.spending_vs_average_bar(empty, jan), Figure)
    assert isinstance(charts.category_over_year_bar(empty, 2026), Figure)
