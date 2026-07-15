from decimal import Decimal

import pandas as pd

from exporter import export_categorized_transactions


def test_export_categorized_transactions(tmp_path):
    df = pd.DataFrame(
        {
            "date": [pd.Timestamp("2026-01-02"), pd.Timestamp("2026-01-05")],
            "account": ["cash back account", "cash back account"],
            "description": ["COSTCO WHOLESAL", "E-TRANSFER ***F5P"],
            "category": ["Grocery", "Misc"],
            "debit": [Decimal("67.19"), None],
            "credit": [None, Decimal("27.00")],
            "net_amount": [Decimal("-67.19"), Decimal("27.00")],
            "balance": [Decimal("42693.52"), Decimal("40475.52")],
            "source_file": ["2026.01 cash back account.csv"] * 2,
        }
    )

    output_folder = tmp_path / "edited"
    output_path = export_categorized_transactions(df, output_folder)

    assert output_path == output_folder / "categorized_transactions.csv"
    assert output_path.exists()

    written = pd.read_csv(output_path)
    assert list(written["date"]) == ["2026-01-02", "2026-01-05"]
    assert list(written["category"]) == ["Grocery", "Misc"]


def test_export_categorized_transactions_overwrites(tmp_path):
    df = pd.DataFrame(
        {
            "date": [pd.Timestamp("2026-01-02")],
            "account": ["cash back account"],
            "description": ["COSTCO WHOLESAL"],
            "category": ["Grocery"],
            "debit": [Decimal("67.19")],
            "credit": [None],
            "net_amount": [Decimal("-67.19")],
            "balance": [Decimal("42693.52")],
            "source_file": ["2026.01 cash back account.csv"],
        }
    )

    output_folder = tmp_path / "edited"
    export_categorized_transactions(df, output_folder)
    output_path = export_categorized_transactions(df, output_folder)

    assert len(list(output_folder.iterdir())) == 1
    assert output_path.exists()
