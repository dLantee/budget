from decimal import Decimal

import pandas as pd

from budget.io.exporter import apply_edits, combine_transactions, export_transactions, save_transactions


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
    written = export_transactions(_make_df(), output_folder)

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
    export_transactions(df, output_folder)

    credit_rows = pd.read_csv(output_folder / "2026.01_credit.csv")
    assert list(credit_rows["description"]) == ["COSTCO WHOLESAL"]


def test_export_writes_no_file_when_all_rows_ignored(tmp_path):
    df = _make_df()
    df.loc[df["source_file"] == "2026.02_debit.csv", "category"] = "Ignore"

    output_folder = tmp_path / "edited"
    written = export_transactions(df, output_folder)

    written_names = {p.name for p in written}
    assert written_names == {"2026.01_credit.csv"}
    assert not (output_folder / "2026.02_debit.csv").exists()


def test_export_skips_existing_files(tmp_path):
    output_folder = tmp_path / "edited"
    output_folder.mkdir(parents=True)
    existing_path = output_folder / "2026.01_credit.csv"
    existing_path.write_text("date,account,description,category,notes\n2026-01-02,credit,hand-edited,Grocery,my note\n")

    written = export_transactions(_make_df(), output_folder)

    written_names = {p.name for p in written}
    assert written_names == {"2026.02_debit.csv"}
    assert "hand-edited" in existing_path.read_text()
    assert "my note" in existing_path.read_text()


def _write_edited_csv(folder, name, rows_csv_body):
    folder.mkdir(parents=True, exist_ok=True)
    header = "date,account,description,category,notes,debit,credit,net_amount,balance,source_file\n"
    (folder / name).write_text(header + rows_csv_body)


def test_combine_transactions(tmp_path):
    edited_folder = tmp_path / "edited"
    _write_edited_csv(
        edited_folder,
        "2026.01_credit.csv",
        "2026-01-02,credit,COSTCO WHOLESAL,Grocery,bought too much snacks,67.19,,-67.19,42693.52,2026.01_credit.csv\n",
    )
    _write_edited_csv(
        edited_folder,
        "2026.02_debit.csv",
        "2026-02-01,debit,APPLE.COM/BILL,Misc,,10.00,,-10.00,100.00,2026.02_debit.csv\n",
    )

    combined = combine_transactions(edited_folder)

    assert len(combined) == 2
    assert pd.api.types.is_datetime64_any_dtype(combined["date"])
    assert combined.loc[combined["notes"] != "", "notes"].iloc[0] == "bought too much snacks"
    assert combined.iloc[0]["debit"] == Decimal("67.19") or combined.iloc[1]["debit"] == Decimal("67.19")
    assert (edited_folder / "all_transactions.csv").exists()


def test_combine_transactions_does_not_duplicate_on_rerun(tmp_path):
    edited_folder = tmp_path / "edited"
    _write_edited_csv(
        edited_folder,
        "2026.01_credit.csv",
        "2026-01-02,credit,COSTCO WHOLESAL,Grocery,,67.19,,-67.19,42693.52,2026.01_credit.csv\n",
    )

    combine_transactions(edited_folder)
    combined_again = combine_transactions(edited_folder)

    assert len(combined_again) == 1


def test_combine_transactions_empty_folder_raises(tmp_path):
    try:
        combine_transactions(tmp_path)
        assert False, "expected FileNotFoundError"
    except FileNotFoundError:
        pass


def test_save_transactions_overwrites_existing_file(tmp_path):
    output_folder = tmp_path / "edited"
    output_folder.mkdir(parents=True)
    existing_path = output_folder / "2026.01_credit.csv"
    existing_path.write_text("date,account,description,category,notes\n2026-01-02,credit,stale,Misc,old note\n")

    df = _make_df()
    df.loc[0, "category"] = "Grocery"
    df.loc[0, "notes"] = "corrected"
    written = save_transactions(df, output_folder)

    written_names = {p.name for p in written}
    assert written_names == {"2026.01_credit.csv", "2026.02_debit.csv"}

    credit_rows = pd.read_csv(output_folder / "2026.01_credit.csv")
    assert list(credit_rows["notes"].fillna("")) == ["corrected", ""]
    assert "stale" not in credit_rows["description"].values


def test_apply_edits_only_touches_edited_index_rows():
    full = _make_df()  # 3 rows, default RangeIndex 0..2
    # simulate the editor showing only a filtered subset (row 1) with a changed category/notes
    edited = full.loc[[1]].copy()
    edited.loc[1, "category"] = "Travel"
    edited.loc[1, "notes"] = "reclassified"

    result = apply_edits(full, edited)

    # only row 1 changed
    assert result.loc[1, "category"] == "Travel"
    assert result.loc[1, "notes"] == "reclassified"
    # untouched rows keep their original values
    assert result.loc[0, "category"] == full.loc[0, "category"]
    assert result.loc[2, "category"] == full.loc[2, "category"]
    # non-editable columns preserved (Decimal debit intact)
    assert result.loc[0, "debit"] == full.loc[0, "debit"]
    # original df not mutated
    assert full.loc[1, "category"] != "Travel"
