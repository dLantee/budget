from decimal import Decimal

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
    assert caps["Grocery"] == Decimal("650")
    assert "Education" not in caps  # no cap set for Education

    keywords = settings.category_keywords(s)
    assert "COSTCO" in keywords["Grocery"]
    assert keywords["Misc"] == []  # fallback has no keywords

    assert settings.data_folders(s) == (
        config.DEFAULT_DATA_FOLDER, config.RAW_SUBDIR, config.EDITED_SUBDIR,
    )


def test_save_and_load_roundtrip(tmp_path):
    path = tmp_path / "user_settings.json"
    s = settings.default_settings()
    s["data_folder"] = "X:/somewhere"
    settings.save_settings(s, path)

    loaded = settings.load_settings(path)
    assert loaded["data_folder"] == "X:/somewhere"
    assert settings.category_caps(loaded)["Grocery"] == Decimal("650")


def test_load_missing_file_returns_defaults(tmp_path):
    loaded = settings.load_settings(tmp_path / "does_not_exist.json")
    assert settings.data_folders(loaded)[0] == config.DEFAULT_DATA_FOLDER


def test_save_rejects_missing_locked_category(tmp_path):
    s = settings.default_settings()
    s["categories"] = [c for c in s["categories"] if c["name"] != "Ignore"]
    with pytest.raises(ValueError):
        settings.save_settings(s, tmp_path / "user_settings.json")
