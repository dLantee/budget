from decimal import Decimal

import pandas as pd

from budget.io.loader import load_transactions

ISO_DATE_CSV = (
    '"2026-01-02","APPLE.COM/BILL    _V","67.19",,"42693.52"\n'
    '"2026-01-05","E-TRANSFER ***F5P",,"27","40475.52"\n'
)

MDY_DATE_CSV = (
    "02/01/2026,SQUARE ONE INSURANCE S,41.66,,2673.43\n"
    "01/31/2026,LONDON DRUGS 90,,27.64,2086.18\n"
)


def test_load_transactions(tmp_path):
    (tmp_path / "2026.01_debit.csv").write_text(ISO_DATE_CSV)
    (tmp_path / "2026.01_credit.csv").write_text(MDY_DATE_CSV)

    df = load_transactions(tmp_path)

    assert len(df) == 4
    assert set(df["account"]) == {"debit", "credit"}
    assert (df["notes"] == "").all()
    assert df["id"].is_unique          # identity is assigned at load
    assert (df["category_source"] == "auto").all()   # nothing manual yet

    iso_rows = df[df["account"] == "debit"].sort_values("date")
    assert list(iso_rows["date"]) == [pd.Timestamp("2026-01-02"), pd.Timestamp("2026-01-05")]
    assert iso_rows.iloc[0]["debit"] == Decimal("67.19")
    assert iso_rows.iloc[0]["credit"] is None
    assert iso_rows.iloc[0]["net_amount"] == Decimal("-67.19")
    assert iso_rows.iloc[0]["balance"] == Decimal("42693.52")
    assert iso_rows.iloc[0]["category"] == "Misc"  # APPLE.COM/BILL doesn't match any keyword

    mdy_rows = df[df["account"] == "credit"].sort_values("date")
    assert list(mdy_rows["date"]) == [pd.Timestamp("2026-01-31"), pd.Timestamp("2026-02-01")]
    assert mdy_rows.iloc[0]["credit"] == Decimal("27.64")
    assert mdy_rows.iloc[0]["net_amount"] == Decimal("27.64")
    assert mdy_rows.iloc[0]["category"] == "Shopping"  # LONDON DRUGS 90
    assert mdy_rows.iloc[1]["category"] == "Utilities"  # SQUARE ONE INSURANCE matches


def test_load_transactions_empty_folder_raises(tmp_path):
    try:
        load_transactions(tmp_path)
        assert False, "expected FileNotFoundError"
    except FileNotFoundError:
        pass
