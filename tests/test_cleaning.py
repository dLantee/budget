from decimal import Decimal

import pandas as pd

from budget.analysis.cleaning import remove_reversal_pairs


def _row(description, debit=None, credit=None, source="2026.01_credit.csv"):
    return {
        "date": pd.Timestamp("2026-01-01"),
        "account": "credit",
        "description": description,
        "category": "Misc",
        "notes": "",
        "debit": Decimal(debit) if debit is not None else None,
        "credit": Decimal(credit) if credit is not None else None,
        "net_amount": Decimal("0"),
        "balance": Decimal("0"),
        "source_file": source,
    }


def _df(rows):
    return pd.DataFrame(rows)


def test_removes_matching_debit_credit_pair():
    # ARKA BROTHERHOOD: -350 then +350 -> both dropped (even a month apart / different file)
    df = _df([
        _row("ARKA BROTHERHOOD", debit="350.00", source="2026.01_credit.csv"),
        _row("ARKA BROTHERHOOD", credit="350.00", source="2026.02_credit.csv"),
        _row("COSTCO WHOLESAL", debit="67.19"),
    ])
    out = remove_reversal_pairs(df)
    assert list(out["description"]) == ["COSTCO WHOLESAL"]


def test_keeps_non_matching_amounts():
    # OFF2FESTIV: real purchase -526.24 with partial refunds +25.86 -> nothing removed
    df = _df([
        _row("OFF2 ENTER* OFF2FESTIV", debit="526.24"),
        _row("OFF2 ENTER* OFF2FESTIV", credit="25.86"),
        _row("OFF2 ENTER* OFF2FESTIV", credit="25.86"),
    ])
    out = remove_reversal_pairs(df)
    assert len(out) == 3


def test_pairs_greedily_leaving_surplus():
    # two -350 debits, one +350 credit -> one pair removed, one debit kept
    df = _df([
        _row("ARKA BROTHERHOOD", debit="350.00"),
        _row("ARKA BROTHERHOOD", debit="350.00"),
        _row("ARKA BROTHERHOOD", credit="350.00"),
    ])
    out = remove_reversal_pairs(df)
    assert len(out) == 1
    assert out.iloc[0]["debit"] == Decimal("350.00")


def test_same_amount_different_description_not_paired():
    df = _df([
        _row("SHOP A", debit="50.00"),
        _row("SHOP B", credit="50.00"),
    ])
    out = remove_reversal_pairs(df)
    assert len(out) == 2
