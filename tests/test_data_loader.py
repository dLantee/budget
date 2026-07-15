from decimal import Decimal

import pandas as pd

from data_loader import load_td_transactions

ISO_DATE_CSV = (
    '"2026-01-02","APPLE.COM/BILL    _V","67.19",,"42693.52"\n'
    '"2026-01-05","E-TRANSFER ***F5P",,"27","40475.52"\n'
)

MDY_DATE_CSV = (
    "02/01/2026,SQUARE ONE INSURANCE S,41.66,,2673.43\n"
    "01/31/2026,LONDON DRUGS 90,,27.64,2086.18\n"
)


def test_load_td_transactions(tmp_path):
    (tmp_path / "2026.01 all inclusive banking plant.csv").write_text(ISO_DATE_CSV)
    (tmp_path / "2026.01 cash back account.csv").write_text(MDY_DATE_CSV)

    df = load_td_transactions(tmp_path)

    assert len(df) == 4
    assert set(df["account"]) == {"all inclusive banking plant", "cash back account"}

    iso_rows = df[df["account"] == "all inclusive banking plant"].sort_values("date")
    assert list(iso_rows["date"]) == [pd.Timestamp("2026-01-02"), pd.Timestamp("2026-01-05")]
    assert iso_rows.iloc[0]["debit"] == Decimal("67.19")
    assert iso_rows.iloc[0]["credit"] is None
    assert iso_rows.iloc[0]["net_amount"] == Decimal("-67.19")
    assert iso_rows.iloc[0]["balance"] == Decimal("42693.52")
    assert iso_rows.iloc[0]["category"] == "Misc"  # APPLE.COM/BILL doesn't match any keyword
    assert iso_rows.iloc[1]["category"] == "Misc"  # E-TRANSFER is a transfer, not spend

    mdy_rows = df[df["account"] == "cash back account"].sort_values("date")
    assert list(mdy_rows["date"]) == [pd.Timestamp("2026-01-31"), pd.Timestamp("2026-02-01")]
    assert mdy_rows.iloc[0]["credit"] == Decimal("27.64")
    assert mdy_rows.iloc[0]["net_amount"] == Decimal("27.64")
    assert mdy_rows.iloc[0]["category"] == "Shopping"  # LONDON DRUGS 90
    assert mdy_rows.iloc[1]["category"] == "Misc"  # SQUARE ONE INSURANCE doesn't match


def test_load_td_transactions_empty_folder_raises(tmp_path):
    try:
        load_td_transactions(tmp_path)
        assert False, "expected FileNotFoundError"
    except FileNotFoundError:
        pass
