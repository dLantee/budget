"""End-to-end: raw -> generated -> merged, and what survives a regeneration."""

import pytest

from budget.analysis.pipeline import build_dataset
from budget.config import DataPaths
from budget.io.store import read_overlay, save_overlay
from budget.schema import MANUAL

RAW_CSV = (
    '"2026-01-02","STARBUCKS #1","5.00",,"100.00"\n'
    '"2026-01-03","COSTCO WHOLESAL","50.00",,"50.00"\n'
)


@pytest.fixture
def paths(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    (raw / "2026.01_debit.csv").write_text(RAW_CSV)
    return DataPaths(data_folder=str(tmp_path))


def _categories(df):
    return dict(zip(df["description"], df["category"]))


def test_build_dataset_uses_default_keywords(paths):
    cats = _categories(build_dataset(paths))
    assert cats["STARBUCKS #1"] == "DineOut"
    assert cats["COSTCO WHOLESAL"] == "Grocery"


def test_build_dataset_respects_custom_keyword_map(paths):
    cats = _categories(build_dataset(paths, keyword_map={"Coffee": ["STARBUCKS"]}))
    assert cats["STARBUCKS #1"] == "Coffee"
    assert cats["COSTCO WHOLESAL"] == "Misc"  # not mapped -> fallback


def test_build_dataset_writes_the_generated_cache(paths):
    build_dataset(paths)
    assert paths.generated_file.exists()


def test_build_dataset_does_not_write_an_overlay(paths):
    """Nothing was edited, so there is nothing to persist."""
    build_dataset(paths)
    assert not paths.edited_file.exists()


def test_raw_files_are_never_modified(paths):
    before = (paths.raw_folder / "2026.01_debit.csv").read_text()
    build_dataset(paths)
    assert (paths.raw_folder / "2026.01_debit.csv").read_text() == before


def test_regeneration_preserves_notes_and_recategorizes(paths):
    """The headline requirement: new rules apply, the user's notes survive."""
    df = build_dataset(paths)
    df.loc[df["description"] == "STARBUCKS #1", "notes"] = "team coffee"
    save_overlay(df, paths.edited_file)

    # a keyword change is just the next load -- no destructive rebuild step
    after = build_dataset(paths, keyword_map={"Coffee": ["STARBUCKS"]})
    row = after[after["description"] == "STARBUCKS #1"].iloc[0]
    assert row["category"] == "Coffee"      # recategorized
    assert row["notes"] == "team coffee"    # preserved


def test_regeneration_preserves_a_manual_category(paths):
    df = build_dataset(paths)
    starbucks = df["description"] == "STARBUCKS #1"
    df.loc[starbucks, ["category", "category_source"]] = ["Grocery", MANUAL]
    save_overlay(df, paths.edited_file)

    after = build_dataset(paths, keyword_map={"Coffee": ["STARBUCKS"]})
    assert after.loc[after["description"] == "STARBUCKS #1", "category"].iloc[0] == "Grocery"


def test_resetting_to_auto_restores_the_generated_category(paths):
    df = build_dataset(paths)
    starbucks = df["description"] == "STARBUCKS #1"
    df.loc[starbucks, ["category", "category_source"]] = ["Grocery", MANUAL]
    save_overlay(df, paths.edited_file)

    # hand the row back: source -> auto drops it from the overlay
    df = build_dataset(paths)
    df.loc[df["description"] == "STARBUCKS #1", "category_source"] = "auto"
    save_overlay(df, paths.edited_file)

    after = build_dataset(paths)
    assert after.loc[after["description"] == "STARBUCKS #1", "category"].iloc[0] == "DineOut"


def test_a_new_raw_file_appears_without_regenerating(paths):
    build_dataset(paths)
    (paths.raw_folder / "2026.02_debit.csv").write_text('"2026-02-04","NETFLIX","20.00",,"30.00"\n')
    assert "NETFLIX" in list(build_dataset(paths)["description"])


def test_new_raw_rows_do_not_disturb_existing_notes(paths):
    df = build_dataset(paths)
    df.loc[df["description"] == "COSTCO WHOLESAL", "notes"] = "bulk buy"
    save_overlay(df, paths.edited_file)

    (paths.raw_folder / "2026.02_debit.csv").write_text('"2026-02-04","NETFLIX","20.00",,"30.00"\n')
    after = build_dataset(paths)
    assert after.loc[after["description"] == "COSTCO WHOLESAL", "notes"].iloc[0] == "bulk buy"
    assert after.loc[after["description"] == "NETFLIX", "notes"].iloc[0] == ""


def test_overlay_stays_small(paths):
    """One note must not persist a 692-row snapshot."""
    df = build_dataset(paths)
    df.loc[df["description"] == "COSTCO WHOLESAL", "notes"] = "bulk buy"
    save_overlay(df, paths.edited_file)
    assert len(read_overlay(paths.edited_file)) == 1
