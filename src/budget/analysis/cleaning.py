"""Cleaning steps applied to the combined dataset before analysis.

Cleaning annotates; it never drops rows. A row the user can't see is a row they can't
correct, so anything the rules judge to be non-spending is marked ``Ignore`` and filtered
out at query time by aggregations.outflows/income instead.
"""

from collections import defaultdict, deque

import pandas as pd

from budget.config import IGNORE_CATEGORY


def find_reversal_pairs(df: pd.DataFrame) -> set:
    """Return the index labels of rows that pair off as in-full reversals.

    A reversal is a debit and a credit sharing the SAME description and the SAME amount
    (row.debit == other.credit) -- e.g. a card-verification hold, or a charge refunded in
    full. Matching is greedy and 1:1 per amount, so if an amount has more debits than
    credits (or vice versa) only the matched count pairs off and the surplus is left alone.

    Timing and account are deliberately NOT required to match: real refunds in this data
    come back 4, 28 and 161 days later, sometimes in another statement, so a same-day rule
    would catch none of them. This must therefore run on the combined dataset, not per file.
    """
    pairs: set = set()
    for _description, group in df.groupby("description"):
        credits_by_amount: dict = defaultdict(deque)
        for idx, amount in group.loc[group["credit"].notna(), "credit"].items():
            credits_by_amount[amount].append(idx)

        for idx, amount in group.loc[group["debit"].notna(), "debit"].items():
            queue = credits_by_amount.get(amount)
            if queue:
                pairs.add(idx)
                pairs.add(queue.popleft())
    return pairs


def mark_reversal_pairs(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy with in-full debit/credit reversal pairs categorized ``Ignore``.

    Both rows of each pair are marked. Because outflows/income already exclude Ignore, this
    leaves every total unchanged versus dropping the rows -- but the rows stay visible, so a
    false positive can be found and overridden instead of silently vanishing.

    Assumption: this runs on the auto layer, before user edits are merged in, so it never
    has a manual category to overwrite. The raw source files are never modified.
    """
    out = df.reset_index(drop=True)
    out.loc[sorted(find_reversal_pairs(out)), "category"] = IGNORE_CATEGORY
    return out
