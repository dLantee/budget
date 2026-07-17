"""Persisted, user-editable settings (categories, colors, caps, keywords, folders).

`config.py` holds the shipped DEFAULTS; this module loads/saves user overrides to a JSON
file and exposes accessors that the app injects into the categorizer, loader, pipeline,
and charts. The file is only written when the user saves — until then the app runs off the
defaults built here.
"""

import json
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Mapping

from budget import config

# Repo root: src/budget/settings.py -> parents[2] == repo root.
SETTINGS_PATH = Path(__file__).resolve().parents[2] / "user_settings.json"


_HEX_COLOR = re.compile(r'^#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?$')


@dataclass(frozen=True, slots=True)
class CategorySettings:
    """Validated configuration for one transaction category."""

    name: str
    color: str
    cap: Decimal | None
    keywords: tuple[str, ...]
    in_charts: bool

    @classmethod
    def from_mapping(cls, values: Mapping) -> 'CategorySettings':
        """Normalize one category from its JSON-compatible representation."""
        name = str(values.get('name', '')).strip()
        if not name:
            raise ValueError('Category name cannot be blank')

        color = str(values.get('color') or config.FALLBACK_COLOR).strip()
        if not _HEX_COLOR.fullmatch(color):
            raise ValueError(f'{name}: invalid color {color!r} (use hex like #2a78d6)')

        raw_cap = values.get('cap')
        try:
            cap = None if raw_cap in (None, '') else Decimal(str(raw_cap).strip())
        except InvalidOperation as exc:
            raise ValueError(
                f'{name}: invalid cap {raw_cap!r} (use a number or leave blank)'
            ) from exc

        keywords = tuple(
            str(keyword).strip()
            for keyword in values.get('keywords', ())
            if str(keyword).strip()
        )
        default_visibility = name not in config.DEFAULT_HIDDEN_FROM_CHARTS
        return cls(
            name=name,
            color=color,
            cap=cap,
            keywords=keywords,
            in_charts=bool(values.get('in_charts', default_visibility)),
        )

    def to_dict(self) -> dict:
        """Return a stable JSON-compatible representation."""
        return {
            'name': self.name,
            'color': self.color,
            'cap': str(self.cap) if self.cap is not None else None,
            'keywords': list(self.keywords),
            'in_charts': self.in_charts,
        }


@dataclass(frozen=True, slots=True)
class BudgetSettings:
    """Validated application settings and their derived dashboard views."""

    data_folder: str
    raw_subdir: str
    generated_subdir: str
    edited_subdir: str
    categories: tuple[CategorySettings, ...]

    @classmethod
    def from_mapping(cls, values: Mapping) -> 'BudgetSettings':
        """Build settings from JSON-compatible values, applying legacy defaults."""
        categories = tuple(
            CategorySettings.from_mapping(category)
            for category in values.get('categories', ())
        )
        names = [category.name for category in categories]
        duplicates = sorted({name for name in names if names.count(name) > 1})
        if duplicates:
            raise ValueError('Duplicate categories: ' + ', '.join(duplicates))

        missing = [name for name in config.LOCKED_CATEGORIES if name not in names]
        if missing:
            raise ValueError('Required categories missing: ' + ', '.join(missing))

        return cls(
            data_folder=str(values.get('data_folder', config.DEFAULT_DATA_FOLDER)),
            raw_subdir=str(values.get('raw_subdir', config.RAW_SUBDIR)),
            generated_subdir=str(values.get('generated_subdir', config.GENERATED_SUBDIR)),
            edited_subdir=str(values.get('edited_subdir', config.EDITED_SUBDIR)),
            categories=categories,
        )

    @property
    def paths(self) -> config.DataPaths:
        """Locations of the raw, generated, and edited data layers."""
        return config.DataPaths(
            data_folder=self.data_folder,
            raw_subdir=self.raw_subdir,
            generated_subdir=self.generated_subdir,
            edited_subdir=self.edited_subdir,
        )

    @property
    def category_names(self) -> list[str]:
        return [category.name for category in self.categories]

    @property
    def category_colors(self) -> dict[str, str]:
        return {category.name: category.color for category in self.categories}

    @property
    def category_caps(self) -> dict[str, Decimal]:
        return {
            category.name: category.cap
            for category in self.categories
            if category.cap is not None
        }

    @property
    def category_keywords(self) -> dict[str, list[str]]:
        """Ordered categorization rules; category order is match priority."""
        return {category.name: list(category.keywords) for category in self.categories}

    @property
    def chart_categories(self) -> list[str]:
        return [category.name for category in self.categories if category.in_charts]

    def to_dict(self) -> dict:
        """Return a stable JSON-compatible representation."""
        return {
            'data_folder': self.data_folder,
            'raw_subdir': self.raw_subdir,
            'generated_subdir': self.generated_subdir,
            'edited_subdir': self.edited_subdir,
            'categories': [category.to_dict() for category in self.categories],
        }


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
            "in_charts": name not in config.DEFAULT_HIDDEN_FROM_CHARTS,
        })

    return {
        "data_folder": config.DEFAULT_DATA_FOLDER,
        "raw_subdir": config.RAW_SUBDIR,
        "generated_subdir": config.GENERATED_SUBDIR,
        "edited_subdir": config.EDITED_SUBDIR,
        "categories": categories,
    }


def parse_settings(settings: Mapping | BudgetSettings) -> BudgetSettings:
    """Return the typed model, accepting dictionaries at I/O boundaries."""
    if isinstance(settings, BudgetSettings):
        return settings
    return BudgetSettings.from_mapping(settings)


def load_settings(path: str | Path = SETTINGS_PATH) -> BudgetSettings:
    """Return the persisted settings, or the config-based defaults if no file exists."""
    path = Path(path)
    if not path.exists():
        return parse_settings(default_settings())
    with open(path, encoding="utf-8") as fh:
        return parse_settings(json.load(fh))


def save_settings(
    settings: Mapping | BudgetSettings, path: str | Path = SETTINGS_PATH
) -> Path:
    """Validate and atomically persist settings as JSON."""
    model = parse_settings(settings)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(model.to_dict(), indent=2), encoding="utf-8")
    temporary.replace(path)
    return path


# --- accessors: derive the maps the rest of the app consumes ---

def category_names(settings: Mapping | BudgetSettings) -> list[str]:
    return parse_settings(settings).category_names


def category_colors(settings: Mapping | BudgetSettings) -> dict[str, str]:
    return parse_settings(settings).category_colors


def category_caps(settings: Mapping | BudgetSettings) -> dict[str, Decimal]:
    """Category -> cap Decimal, only for categories that have a cap set."""
    return parse_settings(settings).category_caps


def category_keywords(settings: Mapping | BudgetSettings) -> dict[str, list[str]]:
    """Ordered category -> keywords map for categorize() (priority = list order)."""
    return parse_settings(settings).category_keywords


def chart_categories(settings: Mapping | BudgetSettings) -> list[str]:
    """Categories to draw as their own series, in settings order.

    Ignore isn't spending, and Savings and Utilities have their own summary tiles, so all
    three default to hidden — which is also what makes the chart bars sum to exactly the
    Spending tile. A settings file written before this option existed has no `in_charts`
    key, so the default is applied per category rather than blanket-True.
    """
    return parse_settings(settings).chart_categories


def data_folders(settings: Mapping | BudgetSettings) -> config.DataPaths:
    """Where the raw/generated/edited layers live for this user."""
    if isinstance(settings, BudgetSettings):
        return settings.paths
    return config.DataPaths(
        data_folder=settings.get("data_folder", config.DEFAULT_DATA_FOLDER),
        raw_subdir=settings.get("raw_subdir", config.RAW_SUBDIR),
        generated_subdir=settings.get("generated_subdir", config.GENERATED_SUBDIR),
        edited_subdir=settings.get("edited_subdir", config.EDITED_SUBDIR),
    )
