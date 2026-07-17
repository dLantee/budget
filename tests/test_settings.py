import pytest

from budget import config, settings


def test_default_settings_from_config():
    s = settings.default_settings()
    names = settings.category_names(s)
    # category set = union of keyword categories (incl. Ignore) and color categories (incl. Misc)
    expected = set(config.DEFAULT_CATEGORY_KEYWORDS) | set(config.CATEGORY_COLORS)
    assert set(names) == expected
    assert "Misc" in names and "Ignore" in names
    # Ignore has no dedicated color -> falls back
    assert settings.category_colors(s)["Ignore"] == config.FALLBACK_COLOR


def test_accessors_roundtrip_types():
    s = settings.default_settings()

    colors = settings.category_colors(s)
    assert colors["Grocery"] == config.CATEGORY_COLORS["Grocery"]

    caps = settings.category_caps(s)
    assert caps["Grocery"] == config.CATEGORY_CAPS["Grocery"]
    assert "Education" not in caps  # no cap set for Education

    keywords = settings.category_keywords(s)
    assert "COSTCO" in keywords["Grocery"]
    assert keywords["Misc"] == []  # fallback has no keywords

    paths = settings.data_folders(s)
    assert paths.data_folder == config.DEFAULT_DATA_FOLDER
    assert paths.raw_subdir == config.RAW_SUBDIR
    assert paths.generated_subdir == config.GENERATED_SUBDIR
    assert paths.edited_subdir == config.EDITED_SUBDIR


def test_data_folders_defaults_generated_for_a_settings_file_without_it():
    """A user_settings.json written before generated/ existed must still load."""
    legacy = {"data_folder": "X:/somewhere", "raw_subdir": "raw", "edited_subdir": "edited",
              "categories": []}
    assert settings.data_folders(legacy).generated_subdir == config.GENERATED_SUBDIR


def test_data_paths_build_fixed_filenames():
    paths = config.DataPaths(data_folder="X:/data")
    assert paths.generated_file.name == config.DATASET_FILENAME
    assert paths.edited_file.name == config.DATASET_FILENAME
    assert paths.raw_folder.name == "raw"


def test_chart_categories_hides_ignore_savings_and_utilities():
    """Hiding these is what makes the chart bars sum to exactly the Spending tile."""
    names = settings.chart_categories(settings.default_settings())
    assert "Grocery" in names
    for hidden in ("Ignore", "Savings", "Utilities"):
        assert hidden not in names


def test_chart_categories_respects_an_explicit_override():
    s = settings.default_settings()
    for c in s["categories"]:
        if c["name"] == "Utilities":
            c["in_charts"] = True
    assert "Utilities" in settings.chart_categories(s)


def test_chart_categories_defaults_per_category_when_key_absent():
    """A settings file predating in_charts must not suddenly show Savings in the charts."""
    s = settings.default_settings()
    for c in s["categories"]:
        c.pop("in_charts", None)
    names = settings.chart_categories(s)
    assert "Grocery" in names
    assert "Savings" not in names


def test_save_and_load_roundtrip(tmp_path):
    path = tmp_path / "user_settings.json"
    s = settings.default_settings()
    s["data_folder"] = "X:/somewhere"
    settings.save_settings(s, path)

    loaded = settings.load_settings(path)
    assert isinstance(loaded, settings.BudgetSettings)
    assert loaded.data_folder == "X:/somewhere"
    assert settings.category_caps(loaded)["Grocery"] == config.CATEGORY_CAPS["Grocery"]


def test_load_missing_file_returns_defaults(tmp_path):
    loaded = settings.load_settings(tmp_path / "does_not_exist.json")
    assert settings.data_folders(loaded)[0] == config.DEFAULT_DATA_FOLDER


def test_save_rejects_missing_locked_category(tmp_path):
    s = settings.default_settings()
    s["categories"] = [c for c in s["categories"] if c["name"] != "Ignore"]
    with pytest.raises(ValueError):
        settings.save_settings(s, tmp_path / "user_settings.json")


def test_typed_settings_exposes_derived_views():
    model = settings.parse_settings(settings.default_settings())
    assert model.paths.data_folder == config.DEFAULT_DATA_FOLDER
    assert model.category_colors["Grocery"] == config.CATEGORY_COLORS["Grocery"]
    assert model.category_caps["Grocery"] == config.CATEGORY_CAPS["Grocery"]
    assert "COSTCO" in model.category_keywords["Grocery"]
    assert "Ignore" not in model.chart_categories


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("color", "blue", "invalid color"),
        ("cap", "lots", "invalid cap"),
    ],
)
def test_save_validates_category_values(tmp_path, field, value, message):
    values = settings.default_settings()
    values["categories"][0][field] = value
    with pytest.raises(ValueError, match=message):
        settings.save_settings(values, tmp_path / "user_settings.json")


def test_save_rejects_duplicate_category_names(tmp_path):
    values = settings.default_settings()
    values["categories"][1]["name"] = values["categories"][0]["name"]
    with pytest.raises(ValueError, match="Duplicate categories"):
        settings.save_settings(values, tmp_path / "user_settings.json")


def test_save_is_atomic(tmp_path):
    path = tmp_path / "settings" / "user_settings.json"
    settings.save_settings(settings.default_settings(), path)
    assert path.exists()
    assert not path.with_suffix(".json.tmp").exists()
