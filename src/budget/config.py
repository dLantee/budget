"""Shared display/config constants and default data locations."""

from decimal import Decimal

# --- Default data locations (external; raw is read-only, never written) ---
DEFAULT_DATA_FOLDER = "d:/Lib/docs/TD/accounts"
RAW_SUBDIR = "raw"
EDITED_SUBDIR = "edited"

# Fixed category -> color mapping (not data-dependent), so colors stay the same on every
# re-run regardless of which categories dominate spending that run. The first 8 are the
# validated colorblind-safe categorical palette; Education is a rarely-used 9th slot
# (outside that validated set, included so every category still gets a stable color);
# Misc reuses the palette's own muted/"other" role, fitting since it's the uncategorized bucket.
CATEGORY_COLORS = {
    "Grocery": "#2a78d6",
    "Travel": "#008300",
    "Transportation": "#e87ba4",
    "Shopping": "#eda100",
    "DineOut": "#1baf7a",
    "Entertainment": "#eb6834",
    "Utilities": "#4a3aa7",
    "Savings": "#e34948",
    "Education": "#8b5e34",
    "Misc": "#898781",
}

# EDIT THESE to your own monthly budget caps per category. Seeded from historical
# averages as a starting point -- not a recommendation. Categories not listed here
# have no cap.
CATEGORY_CAPS = {
    "Misc": Decimal("1500"),
    "Savings": Decimal("1250"),
    "Travel": Decimal("700"),
    "Grocery": Decimal("650"),
    "DineOut": Decimal("450"),
    "Transportation": Decimal("450"),
    "Shopping": Decimal("350"),
    "Entertainment": Decimal("175"),
    "Utilities": Decimal("150"),
}

WARNING_THRESHOLD = Decimal("0.9")  # >=90% of cap = warning, >=100% = exceeded
STATUS_COLORS = {"ok": "#0ca30c", "warning": "#fab219", "exceeded": "#d03b3b"}

DISCLAIMER = (
    "Educational purposes only. This is not investment or financial advice. "
    "Consult with a licensed professional."
)
