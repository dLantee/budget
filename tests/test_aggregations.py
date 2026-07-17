from decimal import Decimal

import pandas as pd
import pytest

from budget.analysis import aggregations as agg


@pytest.fixture
def dataset(make_row, make_df):
    """Worked example. Outflows 750 = Grocery 150 + Entertainment 20 + Savings 500 + Utilities 80.

    Income 3000 | Spending 170 | Utilities 80 | Savings 500 | Leftover 2250.
    """
    return make_df([
        make_row("COSTCO", "Grocery", debit="100.00", date="2026-01-05"),
        make_row("FRESH ST", "Grocery", debit="50.00", date="2026-02-05"),
        make_row("NETFLIX", "Entertainment", debit="20.00", date="2026-01-10"),
        make_row("TFS TRANSFER", "Savings", debit="500.00", date="2026-01-25"),  # own tile
        make_row("B.C. HYDRO-PAP", "Utilities", debit="80.00", date="2026-01-25"),  # own tile
        make_row("PAYROLL", "Misc", credit="3000.00", date="2026-01-15"),   # income
        make_row("SEND E-TFR", "Ignore", debit="500.00", date="2026-01-20"),  # excl. everywhere
        make_row("TFR-FR SAVINGS", "Ignore", credit="800.00", date="2026-01-20"),  # excl. income
    ])


def test_total_outflows_excludes_only_ignore(dataset):
    # 100 + 50 + 20 + 500 + 80 = 750; the 500 Ignore debit is excluded
    assert agg.total_outflows(dataset) == Decimal("750.00")


def test_total_spending_excludes_ignore_savings_and_utilities(dataset):
    # discretionary only: 100 + 50 + 20 = 170
    assert agg.total_spending(dataset) == Decimal("170.00")


def test_total_income_excludes_ignore(dataset):
    # only the 3000 payroll credit; the 800 Ignore credit is excluded
    assert agg.total_income(dataset) == Decimal("3000.00")


def test_savings_total(dataset):
    assert agg.savings_total(dataset) == Decimal("500.00")


def test_utilities_total(dataset):
    assert agg.utilities_total(dataset) == Decimal("80.00")


def test_leftover(dataset):
    # 3000 - 170 spending - 80 utilities - 500 savings = 2250
    assert agg.leftover(dataset) == Decimal("2250.00")


def test_leftover_identity(dataset):
    """Leftover must equal income - outflows: splitting Spending moves money, never loses it.

    This is what proves the five-tile redesign is numerically neutral.
    """
    assert agg.leftover(dataset) == agg.total_income(dataset) - agg.total_outflows(dataset)


def test_savings_total_only_counts_debits(dataset, make_row, make_df):
    """A withdrawal FROM savings arrives as a credit -- it counts as income, not negative savings.

    Documents a known limitation: there are no Savings credits in the real data today.
    """
    withdrawal = make_df([make_row("TFS WITHDRAWAL", "Savings", credit="200.00")])
    assert agg.savings_total(withdrawal) == Decimal("0")
    assert agg.total_income(withdrawal) == Decimal("200.00")


def test_manual_credit_nets_against_its_category(make_row, make_df):
    """A friend's reimbursement, manually filed under the category it covers, nets against it.

    $79.01 gas (debit) - $30.00 reimbursement (credit, manually re-filed as Transportation)
    -> $49.01 net Transportation spend, and the reimbursement is not double-counted as income.
    """
    df = make_df([
        make_row("PETRO-CANADA", "Transportation", debit="79.01", date="2026-01-05"),
        make_row("E-TFR FROM ALEX", "Transportation", credit="30.00", date="2026-01-06",
                 category_source="manual"),
    ])
    assert agg.spending_by_category(df)["Transportation"] == Decimal("49.01")
    assert agg.total_spending(df) == Decimal("49.01")
    assert agg.total_income(df) == Decimal("0")
    assert agg.leftover(df) == Decimal("-49.01")


def test_auto_categorized_credit_never_nets(make_row, make_df):
    """The same credit, still auto-categorized (e.g. sitting in Misc), nets nothing.

    Only a deliberate manual recategorization signals "this reimburses that category" --
    otherwise a stray payroll/e-transfer credit would silently eat into a category's total.
    """
    df = make_df([
        make_row("PETRO-CANADA", "Transportation", debit="79.01", date="2026-01-05"),
        make_row("E-TFR FROM ALEX", "Misc", credit="30.00", date="2026-01-06"),  # auto
    ])
    assert agg.spending_by_category(df)["Transportation"] == Decimal("79.01")
    assert "Misc" not in agg.spending_by_category(df).index
    assert agg.total_income(df) == Decimal("30.00")


def test_exclude_trend_counts_in_totals_but_not_average(make_row, make_df):
    """A flagged one-off (e.g. a big appliance repair) still counts in the month/category
    totals, but is dropped from the multi-month average used for trend comparisons.
    """
    df = make_df([
        make_row("COSTCO", "Grocery", debit="100.00", date="2026-01-05"),
        make_row("COSTCO", "Grocery", debit="100.00", date="2026-02-05"),
        make_row("FRIDGE REPAIR", "Grocery", debit="500.00", date="2026-02-10",
                 exclude_trend=True),
    ])
    assert agg.spending_by_category(df)["Grocery"] == Decimal("700.00")
    assert agg.total_spending(df) == Decimal("700.00")
    avg = agg.average_monthly_by_category(df)
    assert avg["Grocery"] == Decimal("100.00")  # (100 + 100) / 2 months -- repair excluded


def test_exclude_trend_excluded_from_daily_average_but_not_actual(make_row, make_df):
    """The "actual" curve for a month always includes a flagged row -- only the baseline
    it's compared against (average_daily_cumulative) drops it.
    """
    df = make_df([
        make_row("COSTCO", "Grocery", debit="50.00", date="2026-01-05"),
        make_row("COSTCO", "Grocery", debit="50.00", date="2026-02-05"),
        make_row("FRIDGE REPAIR", "Grocery", debit="500.00", date="2026-02-05",
                 exclude_trend=True),
    ])
    feb = pd.Period("2026-02", "M")
    actual = agg.daily_cumulative_spend(df, "Grocery", feb, through_day=5)
    assert actual[5] == Decimal("550.00")  # actual still includes the repair

    trend = agg.average_daily_cumulative(df, "Grocery", length=5)
    assert trend[5] == Decimal("50.00")  # (Jan 50 + Feb 50) / 2 -- repair excluded


def test_spending_by_category_keeps_savings_and_utilities(dataset):
    """Per-category views run on outflows, so nothing real is hidden from them.

    Chart visibility is a display concern handled by the `in_charts` setting, not here.
    """
    s = agg.spending_by_category(dataset)
    assert s["Grocery"] == Decimal("150.00")
    assert s["Entertainment"] == Decimal("20.00")
    assert s["Savings"] == Decimal("500.00")
    assert s["Utilities"] == Decimal("80.00")
    assert "Ignore" not in s.index


def test_category_month_pivot(dataset):
    pivot = agg.category_month_pivot(dataset)
    jan = pd.Period("2026-01", "M")
    feb = pd.Period("2026-02", "M")
    assert pivot.loc["Grocery", jan] == Decimal("100.00")
    assert pivot.loc["Grocery", feb] == Decimal("50.00")
    assert pivot.loc["Entertainment", feb] == Decimal("0")  # zero-filled


def test_average_monthly_excludes_current_month(dataset):
    # completed months = Jan only (Feb excluded). Grocery Jan = 100 -> avg 100
    feb = pd.Period("2026-02", "M")
    avg = agg.average_monthly_by_category(dataset, exclude_month=feb)
    assert avg["Grocery"] == Decimal("100.00")


def test_annual_totals(dataset):
    t = agg.annual_totals(dataset, 2026)
    assert t.income == Decimal("3000.00")
    assert t.spending == Decimal("170.00")
    assert t.utilities == Decimal("80.00")
    assert t.savings == Decimal("500.00")
    assert t.leftover == Decimal("2250.00")


def test_annual_totals_ignores_other_years(dataset, make_row, make_df):
    combined = make_df(
        list(dataset.to_dict("records"))
        + [make_row("OLD COSTCO", "Grocery", debit="900.00", date="2025-01-05")]
    )
    assert agg.annual_totals(combined, 2026).spending == Decimal("170.00")
    assert agg.annual_totals(combined, 2025).spending == Decimal("900.00")


@pytest.fixture
def daily_dataset(make_row, make_df):
    # Grocery: Jan 100@day5 + 30@day10 (total 130); Feb 50@day5 + 25@day20 (total 75)
    return make_df([
        make_row("COSTCO", "Grocery", debit="100.00", date="2026-01-05"),
        make_row("SAFEWAY", "Grocery", debit="30.00", date="2026-01-10"),
        make_row("FRESH ST", "Grocery", debit="50.00", date="2026-02-05"),
        make_row("NO FRILLS", "Grocery", debit="25.00", date="2026-02-20"),
        make_row("SEND E-TFR", "Ignore", debit="900.00", date="2026-01-05"),  # excluded
    ])


def test_daily_cumulative_spend_runs_and_holds(daily_dataset):
    jan = pd.Period("2026-01", "M")
    s = agg.daily_cumulative_spend(daily_dataset, "Grocery", jan, through_day=10)
    assert s[1] == Decimal("0")       # nothing yet
    assert s[5] == Decimal("100.00")  # first debit lands
    assert s[9] == Decimal("100.00")  # holds flat between spends
    assert s[10] == Decimal("130.00")  # 100 + 30
    assert s.index[-1] == 10           # truncated at through_day


@pytest.fixture
def in_progress_dataset(make_row, make_df):
    # Jan completed (100@5, 30@10 -> 130). Feb is the in-progress (latest) month with data
    # only through day 12 (50@5, 40@12 -> 90 so far); nothing recorded past day 12 yet.
    return make_df([
        make_row("COSTCO", "Grocery", debit="100.00", date="2026-01-05"),
        make_row("SAFEWAY", "Grocery", debit="30.00", date="2026-01-10"),
        make_row("FRESH ST", "Grocery", debit="50.00", date="2026-02-05"),
        make_row("NO FRILLS", "Grocery", debit="40.00", date="2026-02-12"),
    ])


def test_average_daily_cumulative_includes_in_progress_up_to_as_of(in_progress_dataset):
    # Feb (in-progress) has data only through day 12 (as-of), so it contributes to days 1..12.
    avg = agg.average_daily_cumulative(in_progress_dataset, "Grocery", length=31)
    assert avg[5] == Decimal("75")     # (Jan 100 + Feb 50) / 2
    assert avg[12] == Decimal("110")   # (Jan 130 + Feb 90) / 2 — both reach day 12
    # Beyond Feb's as-of day only Jan (completed) contributes.
    assert avg[13] == Decimal("130")   # Jan alone (Feb has no data past day 12)
    assert avg[31] == Decimal("130")   # Jan alone, held at its total


def test_average_daily_cumulative_short_month_drops_out_past_its_length(make_row, make_df):
    # Feb as the in-progress month has 28 days; only Jan reaches days 29..31.
    df = make_df([
        make_row("COSTCO", "Grocery", debit="100.00", date="2026-01-05"),
        make_row("FRESH ST", "Grocery", debit="60.00", date="2026-02-05"),
        make_row("T&T SUPERMARKET", "Grocery", debit="20.00", date="2026-02-27"),  # as-of = 27
    ])
    avg = agg.average_daily_cumulative(df, "Grocery", length=31)
    assert avg[5] == Decimal("80")    # (Jan 100 + Feb 60) / 2
    assert avg[27] == Decimal("90")   # (Jan 100 + Feb 80) / 2, Feb's last data day
    assert avg[28] == Decimal("100")  # Jan alone (past Feb's as-of day 27)
    assert avg[31] == Decimal("100")  # Jan alone


def test_average_daily_cumulative_empty_when_no_months(make_df):
    avg = agg.average_daily_cumulative(make_df([]), "Grocery")
    assert avg.empty


def test_projected_cumulative_scales_trend_shape():
    actual = pd.Series({15: Decimal("260")}, dtype=object)
    trend = pd.Series({15: Decimal("200"), 30: Decimal("500")}, dtype=object)
    pred = agg.projected_cumulative(actual, trend, as_of_day=15)
    assert pred[15] == Decimal("260")   # continuous with actual (pace_ratio 1.3 * 200)
    assert pred[30] == Decimal("650")   # 1.3 * 500


def test_projected_cumulative_additive_when_trend_zero_at_as_of():
    actual = pd.Series({15: Decimal("100")}, dtype=object)
    trend = pd.Series({15: Decimal("0"), 30: Decimal("300")}, dtype=object)
    pred = agg.projected_cumulative(actual, trend, as_of_day=15)
    assert pred[15] == Decimal("100")   # A_t + (0 - 0)
    assert pred[30] == Decimal("400")   # A_t + (300 - 0)
