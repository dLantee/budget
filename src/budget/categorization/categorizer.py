"""Best-effort spend categorization for bank transaction descriptions."""

from budget.config import DEFAULT_CATEGORY_KEYWORDS


def categorize(description: str, keyword_map: dict[str, list[str]] | None = None) -> str:
    """Guess a spend category for a transaction description via keyword matching.

    Best-effort only: checks each category's keyword list against the uppercased
    description, in the map's order (the priority order), and returns the first match.
    keyword_map defaults to config.DEFAULT_CATEGORY_KEYWORDS but the app passes the
    user's edited keywords from settings instead.

    Returns "Misc" when nothing matches — this includes non-spend rows like credit card
    bill payments, which have no home in the configured categories, so Misc is the
    correct (not a fallback-of-failure) result for them. Outgoing e-transfers and
    inter-account transfers (SEND E-TFR, TFR-TO/FR, PTS TO, paying off a credit card)
    land in Ignore; internal transfers to savings/investment accounts, bank fees/rebates,
    and utility bills land in the dedicated Savings/Ignore/Utilities categories. Incoming
    interac e-transfers ("E-TRANSFER") are deliberately NOT ignored — they can be real
    money received from other people, so they fall through to Misc (and count as income
    when they are credits).
    """
    keyword_map = keyword_map if keyword_map is not None else DEFAULT_CATEGORY_KEYWORDS
    upper = description.upper()
    for category, keywords in keyword_map.items():
        if any(keyword in upper for keyword in keywords):
            return category
    return "Misc"
