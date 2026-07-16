"""Streamlit dashboard: review transactions and chart spending by category.

First-draft sketch -- presentation layer only, reuses the data_loader/categorizer/
exporter business logic as-is. Run with: streamlit run src/app.py
"""

from decimal import Decimal

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

from budget.config import CATEGORY_CAPS, CATEGORY_COLORS, DISCLAIMER, STATUS_COLORS, WARNING_THRESHOLD
from budget.io.loader import load_transactions
from budget.io.exporter import combine_transactions, export_transactions, save_transactions

st.set_page_config(page_title="Budget Dashboard", layout="wide")


@st.cache_data(show_spinner="Loading transactions...")
def load_pipeline(raw_folder: str, edited_folder: str) -> pd.DataFrame:
    """Run the same raw -> categorize -> export -> combine pipeline as the notebook."""
    raw_data = load_transactions(raw_folder)
    export_transactions(raw_data, edited_folder)
    return combine_transactions(edited_folder)


def spending_only(df: pd.DataFrame) -> pd.DataFrame:
    """debit-only (money out), Ignore rows excluded -- see annual_budget.ipynb for why."""
    out = df[df["debit"].notna() & (df["category"] != "Ignore")].copy()
    out["month"] = out["date"].dt.to_period("M")
    return out


def monthly_pie_figure(spend: pd.DataFrame, month) -> plt.Figure:
    fig, ax = plt.subplots(figsize=(5, 5))
    month_totals = (
        spend.loc[spend["month"] == month]
        .groupby("category")["debit"]
        .apply(lambda s: sum(s, Decimal("0")))
    )
    values = [float(v) for v in month_totals.values]
    colors = [CATEGORY_COLORS[cat] for cat in month_totals.index]
    ax.pie(
        values, colors=colors,
        autopct=lambda pct, vals=values: f"${(pct / 100 * sum(vals)):,.0f}" if pct >= 5 else "",
        startangle=90, textprops={"color": "#0b0b0b"},
    )
    ax.set_title(str(month))
    return fig


def average_vs_current_figure(spend: pd.DataFrame, months: list) -> plt.Figure:
    completed_months = months[:-1]
    completed_spend = spend[spend["month"].isin(completed_months)]
    category_totals = (
        completed_spend.groupby("category")["debit"]
        .apply(lambda s: sum(s, Decimal("0")))
        .reindex(CATEGORY_COLORS.keys(), fill_value=Decimal("0"))
    )
    category_averages = (category_totals / len(completed_months)).sort_values(ascending=False)

    current_month = months[-1]
    current_totals = (
        spend[spend["month"] == current_month]
        .groupby("category")["debit"]
        .apply(lambda s: sum(s, Decimal("0")))
        .reindex(category_averages.index, fill_value=Decimal("0"))
    )

    fig, ax = plt.subplots(figsize=(8, 6))
    bar_colors = [CATEGORY_COLORS[cat] for cat in category_averages.index]
    bars = ax.barh(
        category_averages.index, [float(v) for v in category_averages.values],
        color=bar_colors, label="Average",
    )
    ax.invert_yaxis()
    ax.set_xlabel("Average monthly spend ($)")
    for bar, value in zip(bars, category_averages.values):
        ax.text(bar.get_width(), bar.get_y() + bar.get_height() / 2, f" ${float(value):,.0f}", va="center")
    ax.scatter(
        [float(v) for v in current_totals.values], category_averages.index,
        marker="D", color="#0b0b0b", s=60, zorder=3, label="Current month to date",
    )
    ax.set_title(f"Average Monthly Spending (excludes in-progress {current_month})")
    ax.legend(loc="lower right")
    return fig


def cap_status_figure(spend: pd.DataFrame, current_month) -> plt.Figure:
    capped_categories = list(CATEGORY_CAPS.keys())
    current_totals = (
        spend[spend["month"] == current_month]
        .groupby("category")["debit"]
        .apply(lambda s: sum(s, Decimal("0")))
        .reindex(capped_categories, fill_value=Decimal("0"))
    )
    statuses = []
    for cat in capped_categories:
        cap, amount = CATEGORY_CAPS[cat], current_totals[cat]
        if amount >= cap:
            statuses.append("exceeded")
        elif amount >= WARNING_THRESHOLD * cap:
            statuses.append("warning")
        else:
            statuses.append("ok")

    fig, ax = plt.subplots(figsize=(8, 6))
    bar_colors = [STATUS_COLORS[s] for s in statuses]
    bars = ax.barh(capped_categories, [float(current_totals[c]) for c in capped_categories], color=bar_colors)
    ax.invert_yaxis()
    ax.set_xlabel("Current month spend ($)")
    for cat, status in zip(capped_categories, statuses):
        amount, cap = current_totals[cat], CATEGORY_CAPS[cat]
        detail = f"OVER by ${float(amount - cap):,.0f}" if status == "exceeded" else f"{float(amount / cap) * 100:.0f}% of cap"
        ax.text(float(amount), capped_categories.index(cat), f" ${float(amount):,.0f} ({detail})", va="center")
    ax.scatter(
        [float(CATEGORY_CAPS[c]) for c in capped_categories], capped_categories,
        marker="|", color="#0b0b0b", s=400, linewidths=2, zorder=3,
    )
    ax.set_title(f"Current Month Spending vs. Category Caps ({current_month})")
    return fig


# --- Sidebar ---
st.sidebar.header("Data source")
data_folder = st.sidebar.text_input("Account data folder", "d:/Lib/docs/TD/accounts")
raw_folder = f"{data_folder}/raw"
edited_folder = f"{data_folder}/edited"
if st.sidebar.button("Reload data"):
    st.cache_data.clear()

edited_data = load_pipeline(raw_folder, edited_folder)
spend = spending_only(edited_data)
months = sorted(spend["month"].unique())

st.title("Budget Dashboard")

overview_tab, monthly_tab, review_tab = st.tabs(["Overview", "Monthly Breakdown", "Review & Edit"])

with overview_tab:
    col1, col2 = st.columns(2)
    with col1:
        st.pyplot(average_vs_current_figure(spend, months))
    with col2:
        st.pyplot(cap_status_figure(spend, months[-1]))

with monthly_tab:
    selected_month = st.selectbox("Month", options=list(reversed(months)), format_func=str)
    st.pyplot(monthly_pie_figure(spend, selected_month))

with review_tab:
    st.caption("Edit category/notes below, then Save changes to write them back to the per-month files in edited/.")
    editable = edited_data.copy()
    editable["date"] = editable["date"].dt.strftime("%Y-%m-%d")
    edited = st.data_editor(
        editable,
        column_config={
            "category": st.column_config.SelectboxColumn(options=list(CATEGORY_COLORS.keys()) + ["Ignore"]),
        },
        disabled=["date", "account", "description", "debit", "credit", "net_amount", "balance", "source_file"],
        use_container_width=True,
        height=500,
    )
    if st.button("Save changes"):
        # only category/notes are actually editable (everything else is `disabled` above);
        # overlay just those two onto the pristine original so Decimal/Timestamp dtypes
        # in the other columns are never round-tripped through the editor's display types.
        to_save = edited_data.copy()
        to_save["category"] = edited["category"].values
        to_save["notes"] = edited["notes"].values
        written = save_transactions(to_save, edited_folder)
        st.success(f"Saved {len(written)} file(s).")
        st.cache_data.clear()

st.caption(DISCLAIMER)
