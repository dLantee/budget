"""Best-effort spend categorization for bank transaction descriptions."""

CATEGORIES = (
    "Grocery",
    "Travel",
    "Transportation",
    "Shopping",
    "DineOut",
    "Education",
    "Entertainment",
    "Utilities",
    "Savings",
    "Ignore",
    "Misc",
)

# Uppercase substring keywords per category, checked in this priority order.
# Built from the actual merchant descriptions seen in the exports.
_CATEGORY_KEYWORDS: dict[str, list[str]] = {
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


def categorize(description: str) -> str:
    """Guess a spend category for a transaction description via keyword matching.

    Best-effort only: checks each category's keyword list (see _CATEGORY_KEYWORDS)
    against the uppercased description, in a fixed priority order, and returns the
    first match. Returns "Misc" when nothing matches — this includes non-spend rows
    like credit card bill payments, which have no home in the categories defined in
    CLAUDE.md, so Misc is the correct (not a fallback-of-failure) result for them.
    Outgoing e-transfers and inter-account transfers (SEND E-TFR, TFR-TO/FR, PTS TO,
    paying off a credit card) land in Ignore; internal transfers to savings/investment
    accounts, bank fees/rebates, and utility bills land in the dedicated
    Savings/Ignore/Utilities categories. Incoming interac e-transfers ("E-TRANSFER")
    are deliberately NOT ignored — they can be real money received from other people,
    so they fall through to Misc (and count as income when they are credits).
    """
    upper = description.upper()
    for category, keywords in _CATEGORY_KEYWORDS.items():
        if any(keyword in upper for keyword in keywords):
            return category
    return "Misc"
