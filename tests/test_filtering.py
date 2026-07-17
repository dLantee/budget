from datetime import date

import pytest

from budget.analysis.filtering import FilterSpec, apply_filters


@pytest.fixture
def dataset(make_row, make_df):
    return make_df([
        make_row("COSTCO", "Grocery", debit="100.00", date="2026-01-05", account="credit"),
        make_row("FRESH ST", "Grocery", debit="50.00", date="2026-02-05", account="debit",
                 notes="vet bill"),
        make_row("NETFLIX", "Entertainment", debit="20.00", date="2026-03-10", account="credit"),
        make_row("SEND E-TFR", "Ignore", debit="500.00", date="2026-01-20", account="debit"),
    ])


def _shown(df, *specs, include_ignore=False):
    return list(df[apply_filters(df, specs, include_ignore=include_ignore)]["description"])


def test_ignore_rows_are_hidden_by_default(dataset):
    assert "SEND E-TFR" not in _shown(dataset)


def test_ignore_rows_can_be_shown(dataset):
    """The audit path: reversal pairs are marked Ignore, so this is how you find them."""
    assert "SEND E-TFR" in _shown(dataset, include_ignore=True)


def test_no_specs_shows_everything_but_ignore(dataset):
    assert _shown(dataset) == ["COSTCO", "FRESH ST", "NETFLIX"]


def test_category_filter(dataset):
    assert _shown(dataset, FilterSpec("Category", values=("Grocery",))) == ["COSTCO", "FRESH ST"]


def test_category_filter_matches_any_of_several(dataset):
    spec = FilterSpec("Category", values=("Grocery", "Entertainment"))
    assert _shown(dataset, spec) == ["COSTCO", "FRESH ST", "NETFLIX"]


def test_account_filter(dataset):
    assert _shown(dataset, FilterSpec("Account", values=("credit",))) == ["COSTCO", "NETFLIX"]


def test_unset_spec_constrains_nothing(dataset):
    """A freshly added filter row must not hide everything before it's filled in."""
    assert _shown(dataset, FilterSpec("Category")) == ["COSTCO", "FRESH ST", "NETFLIX"]


def test_date_range_is_inclusive(dataset):
    spec = FilterSpec("Date", start=date(2026, 1, 5), end=date(2026, 2, 5))
    assert _shown(dataset, spec) == ["COSTCO", "FRESH ST"]


def test_date_bounds_are_independently_optional(dataset):
    assert _shown(dataset, FilterSpec("Date", start=date(2026, 2, 1))) == ["FRESH ST", "NETFLIX"]
    assert _shown(dataset, FilterSpec("Date", end=date(2026, 1, 31))) == ["COSTCO"]


def test_text_filter_is_case_insensitive_substring(dataset):
    assert _shown(dataset, FilterSpec("Description", text="costco")) == ["COSTCO"]


def test_notes_filter_handles_blank_notes(dataset):
    assert _shown(dataset, FilterSpec("Notes", text="vet")) == ["FRESH ST"]


def test_text_filter_treats_input_literally_not_as_regex(dataset):
    """A merchant like "SQ *" must not be compiled as a pattern."""
    assert _shown(dataset, FilterSpec("Description", text="SQ *")) == []


def test_specs_and_together(dataset):
    shown = _shown(
        dataset,
        FilterSpec("Category", values=("Grocery",)),
        FilterSpec("Account", values=("credit",)),
    )
    assert shown == ["COSTCO"]


def test_conflicting_specs_yield_nothing(dataset):
    """The empty result the Details tab has to guard against."""
    shown = _shown(
        dataset,
        FilterSpec("Category", values=("Grocery",)),
        FilterSpec("Description", text="netflix"),
    )
    assert shown == []


def test_empty_frame_yields_empty_mask(make_df):
    df = make_df([])
    assert apply_filters(df, [FilterSpec("Category", values=("Grocery",))]).empty


def test_unknown_field_raises(dataset):
    with pytest.raises(ValueError):
        apply_filters(dataset, [FilterSpec("Nonsense", text="x")])
