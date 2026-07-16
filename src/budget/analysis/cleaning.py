"""Cleaning steps applied to the combined dataset before analysis."""

from collections import defaultdict, deque

import pandas as pd


def remove_reversal_pairs(df: pd.DataFrame) -> pd.DataFrame:
    """Drop "take money and immediately sent back" debit/credit reversal pairs.

    A reversal is a debit and a credit that share the SAME description and the SAME
    amount (row.debit == other.credit) — e.g. a card-verification hold or a charge
    that is refunded in full. Both rows are dropped. Matching is greedy and 1:1 per
    amount, so if an amount appears more debits than credits (or vice versa) only the
    matched count is removed and the surplus is kept. Timing/account are NOT required
    to match: a pair may span months or accounts, so this must run on the combined
    dataset. Amounts that differ (a real purchase with a partial refund) are left
    untouched.

    Returns a new DataFrame with the paired rows removed and the index reset. The raw
    source files are never modified — this operates purely on the in-memory dataset.
    """
    df = df.reset_index(drop=True)
    to_drop: set[int] = set()

    for _description, group in df.groupby("description"):
        credits_by_amount: dict = defaultdict(deque)
        for idx, amount in group.loc[group["credit"].notna(), "credit"].items():
            credits_by_amount[amount].append(idx)

        for idx, amount in group.loc[group["debit"].notna(), "debit"].items():
            queue = credits_by_amount.get(amount)
            if queue:
                to_drop.add(idx)
                to_drop.add(queue.popleft())

    return df.drop(index=to_drop).reset_index(drop=True)
