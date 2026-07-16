"""Streamlit budget dashboard (presentation layer only).

All data/analysis/figure logic lives in the ``budget`` package; this file just wires
it to Streamlit widgets. Run with:  streamlit run src/app.py
"""

from decimal import Decimal, InvalidOperation

import pandas as pd
import streamlit as st

from budget import settings as settings_mod
from budget.analysis import aggregations as agg
from budget.analysis.pipeline import build_dataset, rebuild_dataset
from budget.config import DISCLAIMER, FALLBACK_COLOR
from budget.io.exporter import save_transactions
from budget.viz import charts

st.set_page_config(page_title="Budget Dashboard", layout="wide")


@st.cache_data(show_spinner="Loading transactions...")
def load(data_folder, raw_subdir, edited_subdir, keyword_map) -> pd.DataFrame:
    return build_dataset(data_folder, raw_subdir, edited_subdir, keyword_map)


def money(value) -> str:
    return f"${float(value):,.2f}"


def month_slice(df: pd.DataFrame, month) -> pd.DataFrame:
    return df[df["date"].dt.to_period("M") == month]


# --- Settings drive everything ---
settings = settings_mod.load_settings()
data_folder, raw_subdir, edited_subdir = settings_mod.data_folders(settings)
colors = settings_mod.category_colors(settings)
caps = settings_mod.category_caps(settings)
keyword_map = settings_mod.category_keywords(settings)
category_names = settings_mod.category_names(settings)

st.sidebar.header("Data source")
st.sidebar.caption(f"{data_folder}/{raw_subdir}")
if st.sidebar.button("Reload data"):
    st.cache_data.clear()
    st.rerun()

data_ok, load_error, df = True, None, None
try:
    df = load(data_folder, raw_subdir, edited_subdir, keyword_map)
except Exception as exc:  # bad/missing folder etc. -- keep the app usable via Settings
    data_ok, load_error = False, exc

st.title("Budget Dashboard")
details_tab, annual_tab, edit_tab, settings_tab = st.tabs(
    ["Details (month)", "Annual", "Review & Edit", "Settings"]
)


def _needs_data() -> bool:
    if not data_ok:
        st.warning(f"Couldn't load data: {load_error}\n\nFix the data folder in the Settings tab.")
        return False
    return True


# --- Details tab ---
with details_tab:
    if _needs_data():
        months = agg.list_months(df)
        selected_month = st.selectbox("Month", options=list(reversed(months)), format_func=str)
        m = month_slice(df, selected_month)

        c1, c2, c3 = st.columns(3)
        c1.metric("Income", money(agg.total_income(m)))
        c2.metric("Spending", money(agg.total_spending(m)))
        c3.metric("Net savings", money(agg.net_savings(m)))

        st.subheader("This month vs. average & cap")
        st.pyplot(charts.spending_vs_average_bar(df, selected_month, colors=colors, caps=caps),
                  width="content")

# --- Annual tab ---
with annual_tab:
    if _needs_data():
        years = sorted(df["date"].dt.year.unique())
        selected_year = st.selectbox("Year", options=list(reversed(years)))
        inc, spend, net = agg.annual_totals(df, selected_year)

        c1, c2, c3 = st.columns(3)
        c1.metric("Total income", money(inc))
        c2.metric("Total spending", money(spend))
        c3.metric("Net savings", money(net))

        st.subheader("Monthly spending by category")
        st.pyplot(charts.monthly_pie_grid(df, colors=colors), width="content")

        st.subheader("Category × month ($)")
        pivot = agg.category_month_pivot(df)
        pivot_display = pivot.astype(float).round(2)
        pivot_display.columns = [c.strftime("%b") for c in pivot_display.columns]
        st.dataframe(pivot_display, width="stretch")

        st.subheader("Monthly trend by category")
        trend_options = list(agg.spending_by_category(df).index)
        trend_selected = st.multiselect("Categories", options=trend_options, default=trend_options)
        if not trend_selected:
            st.info("Select at least one category to show the trend.")
        else:
            st.pyplot(
                charts.category_month_lines(df, colors=colors, categories=trend_selected),
                width="content",
            )

        st.subheader("Spending by category over the year")
        st.pyplot(charts.category_over_year_bar(df, selected_year, colors=colors), width="content")

# --- Review & Edit tab ---
with edit_tab:
    if _needs_data():
        st.caption("Edit category / notes below, then Save to write the changes back to the "
                   "per-month files in edited/. (Raw files are never modified.)")
        editable = df.copy()
        editable["date"] = editable["date"].dt.strftime("%Y-%m-%d")
        edited = st.data_editor(
            editable,
            column_config={
                "category": st.column_config.SelectboxColumn(options=category_names),
            },
            disabled=["date", "account", "description", "debit", "credit",
                      "net_amount", "balance", "source_file"],
            width="stretch",
            height=500,
        )

        col_save, col_export = st.columns(2)
        with col_save:
            if st.button("Save changes"):
                to_save = df.copy()
                to_save["category"] = edited["category"].values
                to_save["notes"] = edited["notes"].values
                written = save_transactions(to_save, f"{data_folder}/{edited_subdir}")
                st.success(f"Saved {len(written)} file(s).")
                st.cache_data.clear()
        with col_export:
            st.download_button(
                "Export transactions as CSV",
                data=editable.to_csv(index=False).encode("utf-8"),
                file_name="transactions_export.csv",
                mime="text/csv",
            )

# --- Settings tab ---
with settings_tab:
    st.subheader("Data folders")
    new_data_folder = st.text_input("Data folder", data_folder)
    fc1, fc2 = st.columns(2)
    new_raw = fc1.text_input("Raw subfolder (read-only source)", raw_subdir)
    new_edited = fc2.text_input("Edited subfolder", edited_subdir)

    st.subheader("Categories")
    st.caption("Add/remove rows. Misc and Ignore are required (can't be renamed or removed) "
               "but stay otherwise editable. Keywords are comma-separated; color is a hex code "
               "like #2a78d6; cap is a number or blank.")
    cat_rows = pd.DataFrame([
        {
            "name": c["name"],
            "color": c.get("color") or "",
            "cap": c.get("cap") or "",
            "keywords": ", ".join(c.get("keywords", [])),
        }
        for c in settings["categories"]
    ])
    edited_cats = st.data_editor(cat_rows, num_rows="dynamic", width="stretch", key="cat_editor")

    if st.button("Save settings"):
        errors = []
        new_categories = []
        for _, r in edited_cats.iterrows():
            name = str(r["name"]).strip()
            if not name:
                continue
            color = str(r["color"]).strip() or FALLBACK_COLOR
            if not (color.startswith("#") and len(color) in (4, 7)):
                errors.append(f"{name}: invalid color {color!r} (use hex like #2a78d6)")
            cap = str(r["cap"]).strip()
            if cap:
                try:
                    Decimal(cap)
                except InvalidOperation:
                    errors.append(f"{name}: invalid cap {cap!r} (use a number or leave blank)")
            keywords = [k.strip() for k in str(r["keywords"]).split(",") if k.strip()]
            new_categories.append({
                "name": name, "color": color,
                "cap": cap or None, "keywords": keywords,
            })

        new_settings = {
            "data_folder": new_data_folder.strip(),
            "raw_subdir": new_raw.strip(),
            "edited_subdir": new_edited.strip(),
            "categories": new_categories,
        }
        if errors:
            st.error("\n".join(errors))
        else:
            try:
                settings_mod.save_settings(new_settings)
                st.success("Settings saved.")
                st.cache_data.clear()
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))

    st.subheader("Re-categorize existing data")
    st.caption("Keyword / category changes only affect newly generated data. Rebuild "
               "re-categorizes everything from raw and OVERWRITES manual category/notes edits.")
    confirm = st.checkbox("I understand this overwrites my manual edits")
    if st.button("Rebuild from raw", disabled=not confirm):
        rebuild_dataset(data_folder, raw_subdir, edited_subdir, keyword_map)
        st.success("Rebuilt edited files from raw.")
        st.cache_data.clear()
        st.rerun()

st.caption(DISCLAIMER)
