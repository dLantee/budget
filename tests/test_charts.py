"""Smoke tests: each figure builder returns a Figure without error on a small dataset."""

from decimal import Decimal

import matplotlib
import pandas as pd

matplotlib.use("Agg")
from matplotlib.figure import Figure  # noqa: E402

from budget.viz import charts  # noqa: E402


def _row(description, category, debit=None, credit=None, date="2026-01-05"):
    return {
        "date": pd.Timestamp(date),
        "account": "credit",
        "description": description,
        "category": category,
        "notes": "",
        "debit": Decimal(debit) if debit is not None else None,
        "credit": Decimal(credit) if credit is not None else None,
        "net_amount": Decimal("0"),
        "balance": Decimal("0"),
        "source_file": "2026.01_credit.csv",
    }


def _dataset():
    return pd.DataFrame([
        _row("COSTCO", "Grocery", debit="100.00", date="2026-01-05"),
        _row("NETFLIX", "Entertainment", debit="20.00", date="2026-01-10"),
        _row("FRESH ST", "Grocery", debit="50.00", date="2026-02-05"),
        _row("PAYROLL", "Misc", credit="3000.00", date="2026-01-15"),
    ])


def test_builders_return_figures():
    df = _dataset()
    jan, feb = pd.Period("2026-01", "M"), pd.Period("2026-02", "M")
    assert isinstance(charts.monthly_pie(df, jan), Figure)
    assert isinstance(charts.monthly_pie_grid(df), Figure)
    assert isinstance(charts.spending_vs_average_bar(df, feb), Figure)
    assert isinstance(charts.cap_status_bar(df, jan), Figure)
    assert isinstance(charts.category_over_year_bar(df, 2026), Figure)
    assert isinstance(charts.category_month_lines(df), Figure)


def test_category_month_lines_filters_to_selected_categories():
    df = _dataset()  # spend categories: Grocery, Entertainment
    fig = charts.category_month_lines(df, categories=["Grocery"])
    solid = [ln for ln in fig.axes[0].lines if ln.get_linestyle() == "-"]
    assert [ln.get_label() for ln in solid] == ["Grocery"]


def test_builders_accept_custom_colors_and_caps():
    df = _dataset()
    jan = pd.Period("2026-01", "M")
    colors = {"Grocery": "#111111", "Entertainment": "#222222", "Misc": "#333333"}
    caps = {"Grocery": Decimal("120")}
    assert isinstance(charts.monthly_pie(df, jan, colors=colors), Figure)
    assert isinstance(charts.spending_vs_average_bar(df, jan, colors=colors, caps=caps), Figure)
    assert isinstance(charts.cap_status_bar(df, jan, caps=caps), Figure)
    assert isinstance(charts.category_month_lines(df, colors=colors), Figure)


def test_unknown_category_uses_fallback_not_keyerror():
    # a category absent from the supplied colors must not raise
    df = pd.DataFrame([
        _row("MYSTERY SHOP", "Health", debit="42.00", date="2026-01-05"),
        _row("COSTCO", "Grocery", debit="100.00", date="2026-01-06"),
    ])
    colors = {"Grocery": "#111111"}  # no "Health"
    jan = pd.Period("2026-01", "M")
    assert isinstance(charts.monthly_pie(df, jan, colors=colors), Figure)
    assert isinstance(charts.spending_vs_average_bar(df, jan, colors=colors), Figure)
    assert isinstance(charts.category_over_year_bar(df, 2026, colors=colors), Figure)
    assert isinstance(charts.category_month_lines(df, colors=colors), Figure)
