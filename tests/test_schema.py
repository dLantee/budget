"""Stable row identity: the property the whole notes-preservation design rests on."""

from budget.schema import ID_LENGTH, assign_ids


def test_ids_are_unique_and_fixed_length(make_row, make_df):
    df = make_df([
        make_row("COSTCO", "Grocery", debit="100.00", date="2026-01-05"),
        make_row("NETFLIX", "Entertainment", debit="20.00", date="2026-01-10"),
    ])
    out = assign_ids(df)
    assert out["id"].is_unique
    assert all(len(i) == ID_LENGTH for i in out["id"])


def test_ids_are_deterministic(make_row, make_df):
    rows = [make_row("COSTCO", "Grocery", debit="100.00", date="2026-01-05")]
    assert list(assign_ids(make_df(rows))["id"]) == list(assign_ids(make_df(rows))["id"])


def test_recategorizing_does_not_change_the_id(make_row, make_df):
    """The core guarantee: regen changes category, so category must not feed the id."""
    auto = make_df([make_row("MYSTERY", "Misc", debit="42.00")])
    fixed = make_df([make_row("MYSTERY", "Grocery", debit="42.00")])
    assert assign_ids(auto)["id"].iloc[0] == assign_ids(fixed)["id"].iloc[0]


def test_editing_notes_does_not_change_the_id(make_row, make_df):
    blank = make_df([make_row("MYSTERY", "Misc", debit="42.00")])
    noted = make_df([make_row("MYSTERY", "Misc", debit="42.00", notes="vet bill")])
    assert assign_ids(blank)["id"].iloc[0] == assign_ids(noted)["id"].iloc[0]


def test_flagging_exclude_trend_does_not_change_the_id(make_row, make_df):
    plain = make_df([make_row("MYSTERY", "Misc", debit="42.00")])
    flagged = make_df([make_row("MYSTERY", "Misc", debit="42.00", exclude_trend=True)])
    assert assign_ids(plain)["id"].iloc[0] == assign_ids(flagged)["id"].iloc[0]


def test_identical_rows_get_distinct_ids_via_occurrence(make_row, make_df):
    """Real case: two $3.35 Compass taps on the same day, differing only in balance."""
    df = make_df([
        make_row("COMPASS ACCOUNT BURNAB", "Transportation", debit="3.35", date="2026-03-22"),
        make_row("COMPASS ACCOUNT BURNAB", "Transportation", debit="3.35", date="2026-03-22"),
    ])
    out = assign_ids(df)
    assert out["id"].is_unique


def test_balance_is_excluded_from_identity(make_row, make_df):
    """A restated running balance must not churn ids."""
    df = make_df([make_row("COSTCO", "Grocery", debit="100.00")])
    restated = df.copy()
    restated["balance"] = restated["balance"] + 1
    assert assign_ids(df)["id"].iloc[0] == assign_ids(restated)["id"].iloc[0]


def test_distinct_rows_keep_their_ids_when_reordered(make_row, make_df):
    """Rows with distinct keys are order-independent; only true duplicates rely on position."""
    a = make_row("COSTCO", "Grocery", debit="100.00", date="2026-01-05")
    b = make_row("NETFLIX", "Entertainment", debit="20.00", date="2026-01-10")
    forward = assign_ids(make_df([a, b])).set_index("description")["id"]
    reverse = assign_ids(make_df([b, a])).set_index("description")["id"]
    assert forward["COSTCO"] == reverse["COSTCO"]
    assert forward["NETFLIX"] == reverse["NETFLIX"]


def test_different_source_files_get_different_ids(make_row, make_df):
    """The same transaction in two monthly exports is two rows, not one."""
    jan = make_df([make_row("COSTCO", "Grocery", debit="100.00",
                            source_file="2026.01_credit.csv")])
    feb = make_df([make_row("COSTCO", "Grocery", debit="100.00",
                            source_file="2026.02_credit.csv")])
    assert assign_ids(jan)["id"].iloc[0] != assign_ids(feb)["id"].iloc[0]


def test_debit_and_credit_of_same_amount_differ(make_row, make_df):
    """A reversal pair shares description+amount; the debit/credit side must still split them."""
    out = assign_ids(make_df([
        make_row("ARKA BROTHERHOOD", debit="350.00"),
        make_row("ARKA BROTHERHOOD", credit="350.00"),
    ]))
    assert out["id"].is_unique


def test_empty_frame_gets_an_id_column(make_df):
    out = assign_ids(make_df([]))
    assert "id" in out.columns
    assert out.empty
