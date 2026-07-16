"""Streamlit budget dashboard (presentation layer only).

All data/analysis/figure logic lives in the ``budget`` package; this file just wires
it to Streamlit widgets. Run with:  streamlit run src/app.py
"""

import pandas as pd
import streamlit as st

from budget.analysis import aggregations as agg
from budget.analysis.pipeline import build_dataset
from budget.config import CATEGORY_COLORS, DEFAULT_DATA_FOLDER, DISCLAIMER, EDITED_SUBDIR
from budget.io.exporter import save_transactions
from budget.viz import charts

st.set_page_config(page_title="Budget Dashboard", layout="wide")


@st.cache_data(show_spinner="Loading transactions...")
def load(data_folder: str) -> pd.DataFrame:
    return build_dataset(data_folder)


def money(value) -> str:
    return f"${float(value):,.2f}"


def month_slice(df: pd.DataFrame, month) -> pd.DataFrame:
    return df[df["date"].dt.to_period("M") == month]


# --- Sidebar ---
st.sidebar.header("Data source")
data_folder = st.sidebar.text_input("Account data folder", DEFAULT_DATA_FOLDER)
if st.sidebar.button("Reload data"):
    st.cache_data.clear()

df = load(data_folder)
months = agg.list_months(df)
years = sorted(df["date"].dt.year.unique())

st.title("Budget Dashboard")
details_tab, annual_tab, edit_tab = st.tabs(["Details (month)", "Annual", "Review & Edit"])

# --- Details tab ---
with details_tab:
    selected_month = st.selectbox("Month", options=list(reversed(months)), format_func=str)
    m = month_slice(df, selected_month)

    c1, c2, c3 = st.columns(3)
    c1.metric("Income", money(agg.total_income(m)))
    c2.metric("Spending", money(agg.total_spending(m)))
    c3.metric("Net savings", money(agg.net_savings(m)))

    left, right = st.columns(2)
    with left:
        st.subheader("Category spending")
        st.pyplot(charts.monthly_pie(df, selected_month))
    with right:
        st.subheader("Vs. your average")
        st.pyplot(charts.average_vs_month_bar(df, selected_month))

    st.subheader("Against category caps")
    st.pyplot(charts.cap_status_bar(df, selected_month))

# --- Annual tab ---
with annual_tab:
    selected_year = st.selectbox("Year", options=list(reversed(years)))
    inc, spend, net = agg.annual_totals(df, selected_year)

    c1, c2, c3 = st.columns(3)
    c1.metric("Total income", money(inc))
    c2.metric("Total spending", money(spend))
    c3.metric("Net savings", money(net))

    st.subheader("Monthly spending by category")
    st.pyplot(charts.monthly_pie_grid(df))

    st.subheader("Category × month ($)")
    pivot = agg.category_month_pivot(df)
    pivot_display = pivot.astype(float).round(2)
    pivot_display.columns = [str(c) for c in pivot_display.columns]
    st.dataframe(pivot_display, width="stretch")

    st.subheader("Spending by category over the year")
    st.pyplot(charts.category_over_year_bar(df, selected_year))

# --- Review & Edit tab ---
with edit_tab:
    st.caption("Edit category / notes below, then Save to write the changes back to the "
               "per-month files in edited/. (Raw files are never modified.)")
    editable = df.copy()
    editable["date"] = editable["date"].dt.strftime("%Y-%m-%d")
    edited = st.data_editor(
        editable,
        column_config={
            "category": st.column_config.SelectboxColumn(
                options=list(CATEGORY_COLORS.keys()) + ["Ignore"]
            ),
        },
        disabled=["date", "account", "description", "debit", "credit",
                  "net_amount", "balance", "source_file"],
        width="stretch",
        height=500,
    )

    col_save, col_export = st.columns(2)
    with col_save:
        if st.button("Save changes"):
            # overlay only the editable columns onto the pristine (Decimal/Timestamp) df
            to_save = df.copy()
            to_save["category"] = edited["category"].values
            to_save["notes"] = edited["notes"].values
            written = save_transactions(to_save, f"{data_folder}/{EDITED_SUBDIR}")
            st.success(f"Saved {len(written)} file(s).")
            st.cache_data.clear()
    with col_export:
        st.download_button(
            "Export transactions as CSV",
            data=editable.to_csv(index=False).encode("utf-8"),
            file_name="transactions_export.csv",
            mime="text/csv",
        )

st.caption(DISCLAIMER)
