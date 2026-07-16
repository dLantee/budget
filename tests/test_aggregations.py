from decimal import Decimal

import pandas as pd

from budget.analysis import aggregations as agg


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
        _row("FRESH ST", "Grocery", debit="50.00", date="2026-02-05"),
        _row("NETFLIX", "Entertainment", debit="20.00", date="2026-01-10"),
        _row("PAYROLL", "Misc", credit="3000.00", date="2026-01-15"),   # income
        _row("SEND E-TFR", "Ignore", debit="500.00", date="2026-01-20"),  # excluded from spending
        _row("TFR-FR SAVINGS", "Ignore", credit="800.00", date="2026-01-20"),  # excluded from income
    ])


def test_total_spending_excludes_ignore():
    # 100 + 50 + 20 = 170 (the 500 Ignore debit is excluded)
    assert agg.total_spending(_dataset()) == Decimal("170.00")


def test_total_income_excludes_ignore():
    # only the 3000 payroll credit; the 800 Ignore credit is excluded
    assert agg.total_income(_dataset()) == Decimal("3000.00")


def test_net_savings():
    # 3000 income - 170 spending = 2830
    assert agg.net_savings(_dataset()) == Decimal("2830.00")


def test_spending_by_category():
    s = agg.spending_by_category(_dataset())
    assert s["Grocery"] == Decimal("150.00")
    assert s["Entertainment"] == Decimal("20.00")
    assert "Ignore" not in s.index


def test_category_month_pivot():
    pivot = agg.category_month_pivot(_dataset())
    jan = pd.Period("2026-01", "M")
    feb = pd.Period("2026-02", "M")
    assert pivot.loc["Grocery", jan] == Decimal("100.00")
    assert pivot.loc["Grocery", feb] == Decimal("50.00")
    assert pivot.loc["Entertainment", feb] == Decimal("0")  # zero-filled


def test_average_monthly_excludes_current_month():
    # completed months = Jan only (Feb excluded). Grocery Jan = 100 -> avg 100
    feb = pd.Period("2026-02", "M")
    avg = agg.average_monthly_by_category(_dataset(), exclude_month=feb)
    assert avg["Grocery"] == Decimal("100.00")


def test_annual_totals():
    inc, spend, net = agg.annual_totals(_dataset(), 2026)
    assert inc == Decimal("3000.00")
    assert spend == Decimal("170.00")
    assert net == Decimal("2830.00")
