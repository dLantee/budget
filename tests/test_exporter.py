from decimal import Decimal

import pandas as pd

from exporter import export_categorized_transactions


def _make_df():
    return pd.DataFrame(
        {
            "date": [
                pd.Timestamp("2026-01-02"),
                pd.Timestamp("2026-01-05"),
                pd.Timestamp("2026-02-01"),
            ],
            "account": ["credit", "credit", "debit"],
            "description": ["COSTCO WHOLESAL", "E-TRANSFER ***F5P", "APPLE.COM/BILL"],
            "category": ["Grocery", "Misc", "Misc"],
            "notes": ["", "", ""],
            "debit": [Decimal("67.19"), None, Decimal("10.00")],
            "credit": [None, Decimal("27.00"), None],
            "net_amount": [Decimal("-67.19"), Decimal("27.00"), Decimal("-10.00")],
            "balance": [Decimal("42693.52"), Decimal("40475.52"), Decimal("100.00")],
            "source_file": [
                "2026.01_credit.csv",
                "2026.01_credit.csv",
                "2026.02_debit.csv",
            ],
        }
    )


def test_export_writes_one_file_per_source_file(tmp_path):
    output_folder = tmp_path / "edited"
    written = export_categorized_transactions(_make_df(), output_folder)

    written_names = {p.name for p in written}
    assert written_names == {"2026.01_credit.csv", "2026.02_debit.csv"}

    credit_rows = pd.read_csv(output_folder / "2026.01_credit.csv")
    assert list(credit_rows["date"]) == ["2026-01-02", "2026-01-05"]
    assert list(credit_rows["category"]) == ["Grocery", "Misc"]

    debit_rows = pd.read_csv(output_folder / "2026.02_debit.csv")
    assert len(debit_rows) == 1


def test_export_drops_ignore_category_rows(tmp_path):
    df = _make_df()
    df.loc[1, "category"] = "Ignore"  # E-TRANSFER ***F5P

    output_folder = tmp_path / "edited"
    export_categorized_transactions(df, output_folder)

    credit_rows = pd.read_csv(output_folder / "2026.01_credit.csv")
    assert list(credit_rows["description"]) == ["COSTCO WHOLESAL"]


def test_export_writes_no_file_when_all_rows_ignored(tmp_path):
    df = _make_df()
    df.loc[df["source_file"] == "2026.02_debit.csv", "category"] = "Ignore"

    output_folder = tmp_path / "edited"
    written = export_categorized_transactions(df, output_folder)

    written_names = {p.name for p in written}
    assert written_names == {"2026.01_credit.csv"}
    assert not (output_folder / "2026.02_debit.csv").exists()


def test_export_skips_existing_files(tmp_path):
    output_folder = tmp_path / "edited"
    output_folder.mkdir(parents=True)
    existing_path = output_folder / "2026.01_credit.csv"
    existing_path.write_text("date,account,description,category,notes\n2026-01-02,credit,hand-edited,Grocery,my note\n")

    written = export_categorized_transactions(_make_df(), output_folder)

    written_names = {p.name for p in written}
    assert written_names == {"2026.02_debit.csv"}
    assert "hand-edited" in existing_path.read_text()
    assert "my note" in existing_path.read_text()
