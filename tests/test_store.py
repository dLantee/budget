"""The overlay layer: what gets persisted, and what a regeneration is allowed to change."""

from decimal import Decimal

import pandas as pd
import pytest

from budget.io.store import (
    apply_edits,
    build_overlay,
    mark_manual_edits,
    merge_overlay,
    read_dataset,
    read_overlay,
    save_overlay,
    write_dataset,
)
from budget.schema import AUTO, DATASET_COLUMNS, MANUAL


@pytest.fixture
def auto(make_row, make_df):
    """A freshly generated (auto) layer: no notes, every category from the keyword rules."""
    return make_df([
        make_row("COSTCO", "Grocery", debit="100.00", date="2026-01-05"),
        make_row("MYSTERY SHOP", "Misc", debit="42.00", date="2026-01-06"),
        make_row("PAYROLL", "Misc", credit="3000.00", date="2026-01-15"),
    ])


# --- dataset round-trip ---

def test_write_then_read_dataset_preserves_types(auto, tmp_path):
    path = write_dataset(auto, tmp_path / "generated" / "transactions.csv")
    back = read_dataset(path)
    assert list(back.columns) == list(DATASET_COLUMNS)
    assert back["date"].iloc[0] == pd.Timestamp("2026-01-05")
    assert back["debit"].iloc[0] == Decimal("100.00")   # Decimal, not float
    assert back["credit"].iloc[0] is None
    assert list(back["id"]) == list(auto["id"])


def test_write_then_read_dataset_preserves_exclude_trend(auto, tmp_path):
    auto.loc[1, "exclude_trend"] = True
    path = write_dataset(auto, tmp_path / "generated" / "transactions.csv")
    back = read_dataset(path)
    assert list(back["exclude_trend"]) == [False, True, False]


def test_read_dataset_defaults_exclude_trend_when_column_is_missing(auto, tmp_path):
    """A generated/transactions.csv written before this column existed must still load."""
    path = tmp_path / "generated" / "transactions.csv"
    write_dataset(auto, path)
    pre_existing = pd.read_csv(path)
    pre_existing.drop(columns=["exclude_trend"]).to_csv(path, index=False)
    assert (read_dataset(path)["exclude_trend"] == False).all()  # noqa: E712


def test_write_dataset_creates_missing_folders(auto, tmp_path):
    path = write_dataset(auto, tmp_path / "nope" / "deeper" / "transactions.csv")
    assert path.exists()


def test_write_dataset_leaves_no_tmp_file(auto, tmp_path):
    """The atomic write must not litter, or the next glob-free read still sees junk."""
    path = write_dataset(auto, tmp_path / "transactions.csv")
    assert list(path.parent.glob("*.tmp")) == []


# --- overlay shape ---

def test_overlay_holds_only_touched_rows(auto):
    edited = auto.copy()
    edited.loc[1, "notes"] = "vet bill"
    overlay = build_overlay(edited)
    assert list(overlay["notes"]) == ["vet bill"]
    assert len(overlay) == 1  # not 3


def test_overlay_is_empty_when_nothing_was_touched(auto):
    assert build_overlay(auto).empty


def test_overlay_includes_manual_categories_without_notes(auto):
    edited = auto.copy()
    edited.loc[1, ["category", "category_source"]] = ["Grocery", MANUAL]
    assert list(build_overlay(edited)["category"]) == ["Grocery"]


def test_overlay_includes_exclude_trend_flag_alone(auto):
    """Flagging a row as an outlier is, on its own, reason enough to persist it."""
    edited = auto.copy()
    edited.loc[2, "exclude_trend"] = True  # no note, still auto category
    overlay = build_overlay(edited)
    assert len(overlay) == 1
    assert overlay["exclude_trend"].iloc[0] == True  # noqa: E712


def test_read_overlay_returns_none_when_absent(tmp_path):
    assert read_overlay(tmp_path / "transactions.csv") is None


def test_save_then_read_overlay_round_trips(auto, tmp_path):
    path = tmp_path / "edited" / "transactions.csv"
    edited = auto.copy()
    edited.loc[1, "notes"] = "vet bill"
    written = save_overlay(edited, path)
    assert list(written["notes"]) == ["vet bill"]   # returns what it persisted
    assert list(read_overlay(path)["notes"]) == ["vet bill"]


def test_save_then_read_overlay_round_trips_exclude_trend(auto, tmp_path):
    path = tmp_path / "edited" / "transactions.csv"
    edited = auto.copy()
    edited.loc[2, "exclude_trend"] = True
    save_overlay(edited, path)
    assert list(read_overlay(path)["exclude_trend"]) == [True]


# --- merge: the four cases ---

def test_merge_with_no_overlay_returns_auto(auto):
    assert merge_overlay(auto, None).equals(auto[list(DATASET_COLUMNS)])


def test_merge_preserves_notes(auto):
    overlay = pd.DataFrame([{"id": auto["id"].iloc[1], "category": "Misc",
                             "category_source": AUTO, "notes": "vet bill",
                             "exclude_trend": False}])
    merged = merge_overlay(auto, overlay)
    assert merged.set_index("id").loc[auto["id"].iloc[1], "notes"] == "vet bill"


def test_merge_preserves_exclude_trend(auto):
    """Like notes, exclude_trend carries over regardless of category_source."""
    overlay = pd.DataFrame([{"id": auto["id"].iloc[2], "category": "Misc",
                             "category_source": AUTO, "notes": "",
                             "exclude_trend": True}])
    merged = merge_overlay(auto, overlay)
    assert merged.set_index("id").loc[auto["id"].iloc[2], "exclude_trend"] == True  # noqa: E712


def test_merge_recategorizes_auto_rows_but_keeps_manual(make_row, make_df):
    """The core guarantee: regen updates auto categories, manual ones survive untouched."""
    fresh = make_df([
        make_row("STARBUCKS", "DineOut", debit="5.00"),      # rule now says DineOut
        make_row("MYSTERY", "Misc", debit="42.00"),          # rule still says Misc
    ])
    overlay = pd.DataFrame([
        {"id": fresh["id"].iloc[0], "category": "Coffee",   # stale auto value
         "category_source": AUTO, "notes": "", "exclude_trend": False},
        {"id": fresh["id"].iloc[1], "category": "Grocery",  # user's manual fix
         "category_source": MANUAL, "notes": "corner store", "exclude_trend": False},
    ])
    merged = merge_overlay(fresh, overlay).set_index("id")
    assert merged.loc[fresh["id"].iloc[0], "category"] == "DineOut"   # auto -> recategorized
    assert merged.loc[fresh["id"].iloc[1], "category"] == "Grocery"   # manual -> preserved
    assert merged.loc[fresh["id"].iloc[1], "notes"] == "corner store"


def test_merge_adds_new_raw_rows(auto):
    """A new raw file must appear without anyone pressing regenerate."""
    overlay = pd.DataFrame([{"id": auto["id"].iloc[0], "category": "Grocery",
                             "category_source": AUTO, "notes": "old", "exclude_trend": False}])
    assert len(merge_overlay(auto, overlay)) == len(auto)


def test_merge_ignores_overlay_rows_with_unknown_ids(auto):
    """A note for a row whose raw file is gone must not resurrect the row."""
    overlay = pd.DataFrame([{"id": "deadbeefcafe", "category": "Grocery",
                             "category_source": MANUAL, "notes": "orphan",
                             "exclude_trend": False}])
    merged = merge_overlay(auto, overlay)
    assert len(merged) == len(auto)
    assert "orphan" not in list(merged["notes"])


def test_manual_category_overrides_reversal_marking(make_row, make_df):
    """The escape hatch: a false-positive reversal can be forced back into spending."""
    fresh = make_df([make_row("ARKA BROTHERHOOD", "Ignore", debit="350.00")])  # auto-marked
    overlay = pd.DataFrame([{"id": fresh["id"].iloc[0], "category": "Shopping",
                             "category_source": MANUAL, "notes": "real purchase",
                             "exclude_trend": False}])
    assert merge_overlay(fresh, overlay)["category"].iloc[0] == "Shopping"


# --- save keeps what it can't see ---

def test_save_preserves_notes_for_rows_not_in_the_working_frame(auto, tmp_path):
    """Notes must survive a raw file going missing, then coming back."""
    path = tmp_path / "edited" / "transactions.csv"
    edited = auto.copy()
    edited.loc[1, "notes"] = "vet bill"
    save_overlay(edited, path)

    shrunk = edited[edited["id"] != edited["id"].iloc[1]]  # that raw file disappeared
    save_overlay(shrunk, path)

    assert "vet bill" in list(read_overlay(path)["notes"])


def test_save_drops_a_blanked_note(auto, tmp_path):
    path = tmp_path / "edited" / "transactions.csv"
    edited = auto.copy()
    edited.loc[1, "notes"] = "vet bill"
    save_overlay(edited, path)

    edited.loc[1, "notes"] = ""
    save_overlay(edited, path)
    assert read_overlay(path) is None  # nothing left worth persisting


# --- editor merge-back ---

def test_apply_edits_only_touches_the_shown_rows(auto):
    shown = auto[auto["category"] == "Misc"].copy()
    shown["notes"] = "seen"
    result = apply_edits(auto, shown).set_index("id")
    assert result.loc[auto["id"].iloc[0], "notes"] == ""       # not in the view
    assert result.loc[auto["id"].iloc[1], "notes"] == "seen"   # in the view


def test_apply_edits_keeps_money_columns_from_the_full_frame(auto):
    """Guards the Arrow round-trip: editor values must never overwrite Decimals."""
    shown = auto.copy()
    shown["debit"] = 999.0  # what a mangled editor round-trip could hand back
    result = apply_edits(auto, shown)
    assert result["debit"].iloc[0] == Decimal("100.00")


def test_apply_edits_does_not_mutate_the_original(auto):
    shown = auto.copy()
    shown["notes"] = "seen"
    apply_edits(auto, shown)
    assert (auto["notes"] == "").all()


def test_apply_edits_carries_exclude_trend(auto):
    shown = auto.copy()
    shown.loc[2, "exclude_trend"] = True
    result = apply_edits(auto, shown)
    assert result.set_index("id").loc[auto["id"].iloc[2], "exclude_trend"] == True  # noqa: E712


def test_editing_a_category_flags_the_row_manual(auto):
    after = auto.copy()
    after.loc[1, "category"] = "Grocery"
    out = mark_manual_edits(auto, after)
    assert out["category_source"].iloc[1] == MANUAL
    assert out["category_source"].iloc[0] == AUTO   # untouched row stays auto


def test_editing_only_notes_leaves_the_row_auto(auto):
    """A note is not a claim on the category — regen may still recategorize the row."""
    after = auto.copy()
    after.loc[1, "notes"] = "vet bill"
    assert (mark_manual_edits(auto, after)["category_source"] == AUTO).all()
