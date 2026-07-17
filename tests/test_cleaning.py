from decimal import Decimal

import pytest

from budget.analysis import aggregations as agg
from budget.analysis.cleaning import mark_reversal_pairs


@pytest.fixture
def row(make_row):
    """A reversal-test row: description + one amount, everything else fixed."""
    def _row(description, debit=None, credit=None, source_file="2026.01_credit.csv"):
        return make_row(description, debit=debit, credit=credit, source_file=source_file)
    return _row


def test_marks_matching_debit_credit_pair(row, make_df):
    # ARKA BROTHERHOOD: -350 then +350 -> both marked (even a month apart / different file)
    df = make_df([
        row("ARKA BROTHERHOOD", debit="350.00", source_file="2026.01_credit.csv"),
        row("ARKA BROTHERHOOD", credit="350.00", source_file="2026.02_credit.csv"),
        row("COSTCO WHOLESAL", debit="67.19"),
    ])
    out = mark_reversal_pairs(df)
    assert list(out["category"]) == ["Ignore", "Ignore", "Misc"]


def test_no_rows_are_dropped(row, make_df):
    """The whole point of marking: the audit trail survives, so a false positive is fixable."""
    df = make_df([
        row("ARKA BROTHERHOOD", debit="350.00"),
        row("ARKA BROTHERHOOD", credit="350.00"),
    ])
    assert len(mark_reversal_pairs(df)) == len(df)


def test_marking_does_not_change_totals(row, make_df):
    """Marking must be numerically identical to the old drop-the-rows behavior."""
    df = make_df([
        row("COSTCO WHOLESAL", debit="67.19"),
        row("PAYROLL", credit="3000.00"),
        row("ARKA BROTHERHOOD", debit="350.00"),   # reversal pair, nets to zero
        row("ARKA BROTHERHOOD", credit="350.00"),
    ])
    out = mark_reversal_pairs(df)
    assert agg.total_outflows(out) == Decimal("67.19")    # the 350 debit no longer counts
    assert agg.total_income(out) == Decimal("3000.00")    # nor the 350 credit
    assert agg.leftover(out) == agg.leftover(df.drop(index=[2, 3]))


def test_keeps_non_matching_amounts(row, make_df):
    # OFF2FESTIV: real purchase -526.24 with partial refunds +25.86 -> nothing marked
    df = make_df([
        row("OFF2 ENTER* OFF2FESTIV", debit="526.24"),
        row("OFF2 ENTER* OFF2FESTIV", credit="25.86"),
        row("OFF2 ENTER* OFF2FESTIV", credit="25.86"),
    ])
    out = mark_reversal_pairs(df)
    assert not (out["category"] == "Ignore").any()


def test_pairs_greedily_leaving_surplus(row, make_df):
    # two -350 debits, one +350 credit -> one pair marked, the surplus debit left alone
    df = make_df([
        row("ARKA BROTHERHOOD", debit="350.00"),
        row("ARKA BROTHERHOOD", debit="350.00"),
        row("ARKA BROTHERHOOD", credit="350.00"),
    ])
    out = mark_reversal_pairs(df)
    assert list(out["category"]).count("Ignore") == 2
    assert agg.total_outflows(out) == Decimal("350.00")  # the surplus debit still counts


def test_same_amount_different_description_not_paired(row, make_df):
    df = make_df([
        row("SHOP A", debit="50.00"),
        row("SHOP B", credit="50.00"),
    ])
    out = mark_reversal_pairs(df)
    assert not (out["category"] == "Ignore").any()
