"""Persisted, user-editable settings (categories, colors, caps, keywords, folders).

`config.py` holds the shipped DEFAULTS; this module loads/saves user overrides to a JSON
file and exposes accessors that the app injects into the categorizer, loader, pipeline,
and charts. The file is only written when the user saves — until then the app runs off the
defaults built here.
"""

import json
from decimal import Decimal
from pathlib import Path

from budget import config

# Repo root: src/budget/settings.py -> parents[2] == repo root.
SETTINGS_PATH = Path(__file__).resolve().parents[2] / "user_settings.json"


def default_settings() -> dict:
    """Build a settings dict from the config.py defaults.

    Category order follows the default keyword map (the categorizer priority order), with
    any color-only categories (e.g. Misc) appended so every default category is present.
    """
    names = list(config.DEFAULT_CATEGORY_KEYWORDS.keys())
    for name in config.CATEGORY_COLORS:
        if name not in names:
            names.append(name)

    categories = []
    for name in names:
        cap = config.CATEGORY_CAPS.get(name)
        categories.append({
            "name": name,
            "color": config.CATEGORY_COLORS.get(name, config.FALLBACK_COLOR),
            "cap": str(cap) if cap is not None else None,
            "keywords": list(config.DEFAULT_CATEGORY_KEYWORDS.get(name, [])),
        })

    return {
        "data_folder": config.DEFAULT_DATA_FOLDER,
        "raw_subdir": config.RAW_SUBDIR,
        "edited_subdir": config.EDITED_SUBDIR,
        "categories": categories,
    }


def load_settings(path: str | Path = SETTINGS_PATH) -> dict:
    """Return the persisted settings, or the config-based defaults if no file exists."""
    path = Path(path)
    if not path.exists():
        return default_settings()
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def save_settings(settings: dict, path: str | Path = SETTINGS_PATH) -> Path:
    """Write settings to JSON. Raises ValueError if a locked category is missing.

    The locked categories (Misc, Ignore) have hardwired behavior elsewhere, so they must
    always be present; the Settings UI enforces this before calling save.
    """
    names = {c["name"] for c in settings.get("categories", [])}
    missing = [c for c in config.LOCKED_CATEGORIES if c not in names]
    if missing:
        raise ValueError(f"Required categories missing: {', '.join(missing)}")

    path = Path(path)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(settings, fh, indent=2)
    return path


# --- accessors: derive the maps the rest of the app consumes ---

def category_names(settings: dict) -> list[str]:
    return [c["name"] for c in settings["categories"]]


def category_colors(settings: dict) -> dict[str, str]:
    return {c["name"]: c.get("color") or config.FALLBACK_COLOR for c in settings["categories"]}


def category_caps(settings: dict) -> dict[str, Decimal]:
    """Category -> cap Decimal, only for categories that have a cap set."""
    caps = {}
    for c in settings["categories"]:
        if c.get("cap") not in (None, ""):
            caps[c["name"]] = Decimal(str(c["cap"]))
    return caps


def category_keywords(settings: dict) -> dict[str, list[str]]:
    """Ordered category -> keywords map for categorize() (priority = list order)."""
    return {c["name"]: list(c.get("keywords", [])) for c in settings["categories"]}


def data_folders(settings: dict) -> tuple[str, str, str]:
    """(data_folder, raw_subdir, edited_subdir)."""
    return (
        settings.get("data_folder", config.DEFAULT_DATA_FOLDER),
        settings.get("raw_subdir", config.RAW_SUBDIR),
        settings.get("edited_subdir", config.EDITED_SUBDIR),
    )
