"""Streamlit budget dashboard (presentation layer only).

All data/analysis/figure logic lives in the ``budget`` package; this file just wires
it to Streamlit widgets. Run with:  streamlit run src/app.py
"""

import pandas as pd
import streamlit as st

from budget import settings as settings_mod
from budget.analysis import aggregations as agg
from budget.analysis.filtering import FILTER_FIELDS, FilterSpec, apply_filters
from budget.analysis.pipeline import build_dataset
from budget.config import DISCLAIMER, IGNORE_CATEGORY
from budget.io.store import apply_edits, mark_manual_edits, save_overlay
from budget.schema import AUTO, MANUAL
from budget.viz import charts

st.set_page_config(page_title="Budget Dashboard", layout="wide")

EDITABLE_COLUMNS = ["category", "category_source", "notes", "exclude_trend"]


@st.cache_data(show_spinner="Loading transactions...")
def load(paths, keyword_map) -> pd.DataFrame:
    return build_dataset(paths, keyword_map)


def money(value) -> str:
    """Format a Decimal currency value without a float round-trip."""
    return f"${value:,.2f}"


def render_totals(totals, prefix: str = "") -> None:
    """Render the five headline financial metrics in their canonical order."""
    metrics = (
        ("Income", totals.income),
        ("Spending", totals.spending),
        ("Utilities", totals.utilities),
        ("Savings", totals.savings),
        ("Leftover", totals.leftover),
    )
    for column, (label, value) in zip(st.columns(len(metrics)), metrics):
        column.metric(f"{prefix}{label}", money(value))


def filter_controls(df, category_names) -> list[FilterSpec]:
    """Render the filter rows and return the specs.

    One filter row by default; each row picks a field then shows field-appropriate inputs.
    "Add filter" stacks rows that AND together. Widget bounds come from the full dataset --
    never from the filtered result, which can be empty. A row's "✕" reruns the script before
    reaching any widget declared after this function returns -- so nothing this function's
    caller needs can be read *after* calling it without risking Streamlit dropping that
    widget's state for being undeclared on that run. (`include_ignore` learned this the hard
    way: it used to live here as a trailing checkbox and would silently reset to unchecked
    whenever the row above it triggered one of these mid-script reruns.)
    """
    st.session_state.setdefault("re_filter_ids", [0])
    st.session_state.setdefault("re_next_fid", 1)

    today = pd.Timestamp.now().normalize()
    month_start = today.replace(day=1).date()
    month_end = (today + pd.offsets.MonthEnd(0)).date()
    specs = []

    for fid in list(st.session_state.re_filter_ids):
        c_field, c_input, c_rm = st.columns([2, 5, 1])
        field = c_field.selectbox("Filter", FILTER_FIELDS, index=FILTER_FIELDS.index("Date"),
                                  key=f"re_field_{fid}", label_visibility="collapsed")

        if field == "Category":
            vals = c_input.multiselect("Categories", category_names, key=f"re_cat_{fid}",
                                       placeholder="any category", label_visibility="collapsed")
            specs.append(FilterSpec(field, values=tuple(vals)))
        elif field == "Account":
            vals = c_input.multiselect("Accounts", sorted(df["account"].unique()),
                                       key=f"re_acct_{fid}", placeholder="any account",
                                       label_visibility="collapsed")
            specs.append(FilterSpec(field, values=tuple(vals)))
        elif field == "Date":
            lbl_from, in_from, lbl_to, in_to = c_input.columns(
                [1, 3, 1, 3], vertical_alignment="center"
            )
            lbl_from.markdown("From")
            start = in_from.date_input("From", value=month_start, key=f"re_from_{fid}",
                                       label_visibility="collapsed")
            lbl_to.markdown("To")
            end = in_to.date_input("To", value=month_end, key=f"re_to_{fid}",
                                   label_visibility="collapsed")
            specs.append(FilterSpec(field, start=start, end=end))
        else:  # Description / Notes
            text = c_input.text_input(field, key=f"re_text_{fid}",
                                      placeholder=f"{field.lower()} contains…",
                                      label_visibility="collapsed")
            specs.append(FilterSpec(field, text=text))

        if c_rm.button("✕", key=f"re_rm_{fid}", help="Remove filter"):
            st.session_state.re_filter_ids.remove(fid)
            st.rerun()

    return specs


def transaction_table(filtered, category_names):
    """Render the editor and return (what was shown, what came back) -- both carrying `id`.

    st.data_editor has no per-row color (that's a read-only st.dataframe + Styler thing, and
    this table has to stay editable), so row state is surfaced as a leading marker column
    instead: a red dot for Ignore rows, a dark square for a manually-set category.
    """
    editable = filtered.copy()
    editable["date"] = editable["date"].dt.strftime("%Y-%m-%d")
    editable.insert(0, "flags", [
        ("🔴" if category == IGNORE_CATEGORY else "") + ("⬛" if source == MANUAL else "")
        for category, source in zip(editable["category"], editable["category_source"])
    ])
    edited = st.data_editor(
        editable,
        column_config={
            "id": None,  # identity: stable across regenerations, nothing to edit here
            "flags": st.column_config.TextColumn(
                " ", width="small",
                help="🔴 Ignore category (excluded from every total) · ⬛ manually set category",
            ),
            "debit": None,  # net_amount already carries this signed -- raw split just noise
            "credit": None,
            "balance": None,  # running account balance -- not useful for reviewing spend
            "category": st.column_config.SelectboxColumn(options=category_names),
            "category_source": st.column_config.SelectboxColumn(
                "source", options=[AUTO, MANUAL],
                help="auto: recategorized whenever the rules change. "
                     "manual: your choice, left alone. Set back to auto to hand it back.",
            ),
            "exclude_trend": st.column_config.CheckboxColumn(
                "Exclude from trend",
                help="Exclude this one-off transaction (e.g. a tax refund) from the "
                     "average/trend baseline. It still counts in every total -- only "
                     "month-to-month comparisons skip it.",
            ),
        },
        disabled=["flags", "date", "account", "description", "net_amount", "source_file"],
        width="stretch",
        height=600,
    )
    # The editor may not return hidden columns, and must never be trusted to define identity.
    edited = edited.copy()
    edited["id"] = editable["id"]
    return editable, edited


def settings_payload(
    data_folder: str,
    raw_subdir: str,
    generated_subdir: str,
    edited_subdir: str,
    category_rows: pd.DataFrame,
) -> dict:
    """Convert editor rows to the JSON boundary shape; the settings model validates it."""
    categories = []
    for row in category_rows.to_dict("records"):
        name = str(row["name"]).strip()
        if not name:
            continue
        categories.append({
            "name": name,
            "color": str(row["color"]).strip(),
            "cap": str(row["cap"]).strip() or None,
            "keywords": [
                keyword.strip()
                for keyword in str(row["keywords"]).split(",")
                if keyword.strip()
            ],
            "in_charts": bool(row["in_charts"]),
        })
    return {
        "data_folder": data_folder.strip(),
        "raw_subdir": raw_subdir.strip(),
        "generated_subdir": generated_subdir.strip(),
        "edited_subdir": edited_subdir.strip(),
        "categories": categories,
    }


# --- Settings drive everything ---
settings = settings_mod.load_settings()
paths = settings.paths
colors = settings.category_colors
caps = settings.category_caps
keyword_map = settings.category_keywords
category_names = settings.category_names
chart_categories = settings.chart_categories

st.sidebar.header("Data source")
st.sidebar.caption(str(paths.raw_folder))
if st.sidebar.button("Reload data"):
    st.cache_data.clear()
    st.rerun()

data_ok, load_error, df = True, None, None
try:
    df = load(paths, keyword_map)
except Exception as exc:  # bad/missing folder etc. -- keep the app usable via Settings
    data_ok, load_error = False, exc

st.title("Budget Dashboard")
details_tab, annual_tab, settings_tab = st.tabs(["Details (month)", "Annual", "Settings"])


def _needs_data() -> bool:
    if not data_ok:
        st.warning(f"Couldn't load data: {load_error}\n\nFix the data folder in the Settings tab.")
        return False
    return True


# --- Details tab: the filtered table is the source of truth for everything below it ---
with details_tab:
    if _needs_data():
        totals_slot = st.container()  # filled below, once `filtered` exists -- kept at the top

        # Saving reruns the script to pick the edits back up, which would drop a plain
        # st.success before it ever rendered -- so it's carried across the rerun.
        if saved_msg := st.session_state.pop("saved_msg", None):
            st.success(saved_msg)

        st.subheader("Transactions")

        # One row for all table actions. Declared before filter_controls() -- whose per-row
        # "✕" can rerun mid-script -- so the checkbox is always instantiated on every run and
        # never loses its state (see filter_controls' docstring). Add filter/Show Ignore must
        # stay usable even with zero results, so they're filled in now; Save/Export need
        # `edited` and are filled in below once the table exists -- same columns either way,
        # so it's one line regardless of which run fills what.
        b_add, b_ignore, b_save, b_export, _ = st.columns([2, 3, 2, 3, 6])
        include_ignore = b_ignore.checkbox(
            "Show Ignore rows", value=False, key="show_ignore_rows",
            help="Bank-internal noise and reversal pairs. Never counted in the totals; "
                 "show them to check nothing real was swept up.",
        )

        specs = filter_controls(df, category_names)
        filtered = df[apply_filters(df, specs, include_ignore=include_ignore)]

        if b_add.button("➕ Add filter"):
            st.session_state.re_filter_ids.append(st.session_state.re_next_fid)
            st.session_state.re_next_fid += 1
            st.rerun()

        months = agg.list_months(filtered)
        if not months:
            st.info("No transactions match these filters.")
        else:
            focus_month = months[-1]
            st.caption(
                f"Showing {len(filtered)} of {len(df)} transactions · focus month "
                f"**{focus_month}** (the latest in range — move the *To* date back to focus an "
                f"earlier month, keeping *From* where it is so the earlier months stay as baseline)."
            )
            if len(months) < 2:
                st.caption("⚠️ Only one month in range: the average, trend and prediction "
                           "overlays need at least two and are hidden.")

            t = agg.totals(filtered)
            with totals_slot:
                render_totals(t)
                st.caption("Spending is discretionary only — Utilities and Savings are counted "
                           "in their own tiles, so Leftover = Income − Spending − Utilities − "
                           "Savings.")

            editable, edited = transaction_table(filtered, category_names)

            if b_save.button("Save changes"):
                flagged = mark_manual_edits(editable, edited)
                # Merge into the FULL frame: save must never write only the filtered view.
                written = save_overlay(apply_edits(df, flagged), paths.edited_file)
                st.session_state["saved_msg"] = (
                    f"Saved {len(written)} edited row(s). Your notes and manual categories "
                    f"now survive regeneration."
                )
                st.cache_data.clear()
                st.rerun()
            b_export.download_button(
                "Export shown rows",
                data=edited.drop(columns=["debit", "credit", "flags"]).to_csv(index=False)
                .encode("utf-8"),
                file_name="transactions_export.csv",
                mime="text/csv",
            )

            st.subheader("Selected Data Chart")
            st.pyplot(
                charts.spending_vs_average_bar(filtered, focus_month, colors=colors, caps=caps,
                                               categories=chart_categories),
                width="content",
            )

            st.subheader("Current month progress")
            present = list(agg.spending_by_category(filtered).index)
            cat_options = [c for c in present if c in chart_categories]
            if not cat_options:
                st.info("No spending in the charted categories yet.")
            else:
                category = st.selectbox("Category", options=cat_options)
                t1, t2, t3, _ = st.columns([2, 2, 2, 4])
                show_trend = t1.checkbox("Trend", value=True)
                show_cap = t2.checkbox("Cap", value=True)
                show_prediction = t3.checkbox("Prediction", value=True)
                if category not in caps:
                    st.caption(f"No cap set for {category} — add one in Settings to show the "
                               f"cap line.")
                st.pyplot(
                    charts.monthly_progress(filtered, category, focus_month, colors=colors,
                                            caps=caps, show_trend=show_trend, show_cap=show_cap,
                                            show_prediction=show_prediction),
                    width="content",
                )

# --- Annual tab: the whole dataset, sliced by its own Year control ---
with annual_tab:
    if _needs_data():
        totals_slot = st.container()  # filled below, once `selected_year` exists -- kept at the top
        years = sorted(df["date"].dt.year.unique())
        selected_year = st.selectbox("Year", options=list(reversed(years)))
        year_df = df[df["date"].dt.year == selected_year]
        t = agg.annual_totals(df, selected_year)
        with totals_slot:
            render_totals(t, prefix="Total ")

        st.subheader("Category × month ($)")
        st.caption("Every category, including the ones kept out of the charts.")
        pivot = agg.category_month_pivot(year_df)
        pivot_display = pivot.astype(float).round(2)
        pivot_display.columns = [c.strftime("%b") for c in pivot_display.columns]
        st.dataframe(pivot_display, width="stretch")

        st.subheader("Monthly trend by category")
        present = list(agg.spending_by_category(year_df).index)
        trend_options = [c for c in present if c in chart_categories]
        trend_selected = st.multiselect("Categories", options=trend_options,
                                        default=trend_options)
        if not trend_selected:
            st.info("Select at least one category to show the trend.")
        else:
            st.pyplot(
                charts.category_month_lines(year_df, colors=colors, categories=trend_selected,
                                            caps=caps),
                width="content",
            )

        st.subheader("Spending by category over the year")
        st.pyplot(
            charts.category_over_year_bar(df, selected_year, colors=colors, caps=caps,
                                          categories=chart_categories),
            width="content",
        )

# --- Settings tab ---
with settings_tab:
    st.subheader("Data folders")
    new_data_folder = st.text_input("Data folder", paths.data_folder)
    fc1, fc2, fc3 = st.columns(3)
    new_raw = fc1.text_input("Raw subfolder (read-only source)", paths.raw_subdir)
    new_generated = fc2.text_input("Generated subfolder", paths.generated_subdir)
    new_edited = fc3.text_input("Edited subfolder", paths.edited_subdir)

    st.subheader("Categories")
    st.caption("Add/remove rows. Misc and Ignore are required (can't be renamed or removed) "
               "but stay otherwise editable. Keywords are comma-separated; color is a hex code "
               "like #2a78d6; cap is a number or blank. Untick *in charts* to keep a category "
               "out of the per-category charts — Savings and Utilities are already counted in "
               "their own tiles, so hiding them makes the chart bars sum to the Spending tile.")
    cat_rows = pd.DataFrame([
        {
            "name": c.name,
            "color": c.color,
            "cap": str(c.cap) if c.cap is not None else "",
            "in_charts": c.in_charts,
            "keywords": ", ".join(c.keywords),
        }
        for c in settings.categories
    ])
    edited_cats = st.data_editor(cat_rows, num_rows="dynamic", width="stretch", key="cat_editor")

    if st.button("Save settings"):
        try:
            settings_mod.save_settings(settings_payload(
                new_data_folder, new_raw, new_generated, new_edited, edited_cats
            ))
            st.success("Settings saved.")
            st.cache_data.clear()
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))

    st.subheader("Re-categorize existing data")
    st.caption("Re-reads raw and re-applies the keyword rules above. Your notes are kept, and "
               "so is any category you set by hand — those show as `manual` in the table and "
               "are only recategorized if you set them back to `auto`.")
    if st.button("Regenerate from raw"):
        st.cache_data.clear()
        st.rerun()

st.caption(DISCLAIMER)
