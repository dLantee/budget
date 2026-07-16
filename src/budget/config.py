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
}

# Categories with special, hardwired behavior that Settings must not rename/remove:
# Misc is the keyword-less fallback; Ignore is excluded from spend/income and dropped on export.
LOCKED_CATEGORIES = ("Misc", "Ignore")

# Used for any category that appears in the data but has no color in the current settings.
FALLBACK_COLOR = "#898781"

WARNING_THRESHOLD = Decimal("0.9")  # >=90% of cap = warning, >=100% = exceeded
STATUS_COLORS = {"ok": "#0ca30c", "warning": "#fab219", "exceeded": "#d03b3b"}

DISCLAIMER = (
    "Educational purposes only. This is not investment or financial advice. "
    "Consult with a licensed professional."
)
