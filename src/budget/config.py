"""Shared display/config constants and default data locations."""

from decimal import Decimal
from pathlib import Path
from typing import NamedTuple

# --- Default data locations (external; raw is read-only, never written) ---
DEFAULT_DATA_FOLDER = "d:/Lib/docs/TD/accounts"
RAW_SUBDIR = "raw"
GENERATED_SUBDIR = "generated"
EDITED_SUBDIR = "edited"

# Both derived layers are a single file. Never glob a data folder for CSVs: the legacy
# layout kept one file per month, and picking those up would silently duplicate every row.
DATASET_FILENAME = "transactions.csv"


class DataPaths(NamedTuple):
    """Where the three data layers live.

    raw is read-only source; generated is the derived, auto-categorized cache rebuilt on
    every load; edited is the user-edit overlay. A NamedTuple rather than a bare tuple so
    adding a layer doesn't silently break positional unpacking at the call sites.
    """

    data_folder: str = DEFAULT_DATA_FOLDER
    raw_subdir: str = RAW_SUBDIR
    generated_subdir: str = GENERATED_SUBDIR
    edited_subdir: str = EDITED_SUBDIR

    @property
    def raw_folder(self) -> Path:
        return Path(self.data_folder) / self.raw_subdir

    @property
    def generated_file(self) -> Path:
        return Path(self.data_folder) / self.generated_subdir / DATASET_FILENAME

    @property
    def edited_file(self) -> Path:
        return Path(self.data_folder) / self.edited_subdir / DATASET_FILENAME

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
    "Misc": Decimal("300"),
    "Grocery": Decimal("550"),
    "DineOut": Decimal("300"),
    "Transportation": Decimal("250"),
    "Shopping": Decimal("350"),
    "Entertainment": Decimal("175"),
}

# Default keyword map used by categorizer.categorize when no settings override is given.
# Order is the categorizer priority order; Misc is the keyword-less fallback (not listed).
DEFAULT_CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "Grocery": [
        "COSTCO", "SUPERMARKET", "SAFEWAY", "SAVE ON FOODS", "FRESH ST",
        "T&T SUPERMARKET", "NO FRILLS", "NOFRILLS", "7-ELEVEN", "7 ELEVEN",
    ],
    "DineOut": [
        "RESTAURANT", "RESTAURA", "CAFE", "PIZZA", "BURGER", "SUSHI",
        "COFFE", "PUB", "BAR AND", "ROOFTOP", "TIM HORTONS", "STARBUCKS",
        "UBEREATS", "UBER EATS", "TST-", "SQ *", "DONAIR", "BAKERY",
        "BREWING", "BREWERY", "BURRITO", "KITCHEN", "EATS", "DINER",
        "GRILL", "WAFFLES", "ICE CREAM", "STEAKHOUSE", "STEAMWORKS",
        "BREAKFAST", "CHIPOTLE", "DONUT",
    ],
    "Transportation": [
        "SHELL", "CHEVRO", "PETRO-CANADA", "ESSO", "CENTEX", "GAS STATION",
        "IMPARK", "PARKMOBILE", "PARKING", "HANGTAG", "COMPASS", "ICBC",
        "SKYTRAIN", "TRANSIT", "AIR-SERV", "PAYBYPHONE", "BYLAW FINE",
        "INDIGO PARK",
    ],
    "Travel": [
        "AIR CANADA", "AIRLINE", "AMERICAN AI", "CONDOR", "BOOKING.COM",
        "AIRBNB", "HOTEL", "MOTEL", "BCF - ", "DUTY-FREE", "ALOSIM",
    ],
    "Entertainment": [
        "NETFLIX", "SPOTIFY", "DISNEY PLUS", "CRUNCHYROLL", "CINEPLEX",
        "PRIMEVIDEO", "PRIME VIDEO", "STEAM", "EPIC GAMES", "CONCERT",
        "CINEMA", "GROUSE MOUNTAIN", "OFF2FESTIV", "SECOND LIFE",
    ],
    "Shopping": [
        "AMAZON", "CANADIAN TIRE", "DRUG MART", "LONDON DRUGS",
        "HOME HARDWARE", "HOME HARDWA", "EYEWEAR", "UPS STORE",
        "COMPUTER", "CLOTHING",
    ],
    "Education": [
        "TUITION", "COURSE", "UDEMY", "COURSERA", "UNIVERSITY", "COLLEGE",
    ],
    "Utilities": [
        "B.C. HYDRO-PAP", "NOVUS", "SQUARE ONE",
    ],
    "Savings": [
        "TFS", "TD MHA PPP",
    ],
    "Ignore": [
        "PTS TO", "MONTHLY ACCOUNT FEE", "ACCT BAL REBATE", "PREAUTHORIZED PAYMENT",
        "PAYMENT - THANK YOU", "E-TFR", "TFR-TO", "TFR-FR",
    ],
    "Income": [
        # NOT bare "PAY": it's a substring of PAYPAL, PAYBYPHONE, etc. and would
        # miscategorize ordinary debit purchases as income.
        "PAYROLL", "DIRECT DEPOSIT", "DEPOSIT", "INTEREST", "REIMBURSEMENT",
    ],
}

# Categories with special, hardwired behavior that Settings must not rename/remove:
# Misc is the keyword-less fallback; Ignore is excluded from spend/income (its rows are kept
# in the dataset and filtered at query time, so they stay reviewable).
LOCKED_CATEGORIES = ("Misc", "Ignore")

# Categories the metric math treats specially (see analysis.aggregations):
IGNORE_CATEGORY = "Ignore"        # bank-internal noise: excluded from every total
SAVINGS_CATEGORY = "Savings"      # money out, but allocated on purpose -- gets its own tile
UTILITIES_CATEGORY = "Utilities"  # money out, but a fixed bill -- gets its own tile

# Real money, but not discretionary spending: kept out of the Spending tile so the
# per-category chart bars sum to exactly that tile. See DEFAULT_HIDDEN_FROM_CHARTS.
NON_DISCRETIONARY_CATEGORIES = (SAVINGS_CATEGORY, UTILITIES_CATEGORY)

# Default value of each category's `in_charts` setting: these three are excluded from the
# per-category charts (Ignore isn't spending; Savings and Utilities have their own tiles).
DEFAULT_HIDDEN_FROM_CHARTS = (IGNORE_CATEGORY, SAVINGS_CATEGORY, UTILITIES_CATEGORY)

# Used for any category that appears in the data but has no color in the current settings.
FALLBACK_COLOR = "#898781"

WARNING_THRESHOLD = Decimal("0.9")  # >=90% of cap = warning, >=100% = exceeded
STATUS_COLORS = {"ok": "#0ca30c", "warning": "#fab219", "exceeded": "#d03b3b"}

DISCLAIMER = (
    "Educational purposes only. This is not investment or financial advice. "
    "Consult with a licensed professional."
)
