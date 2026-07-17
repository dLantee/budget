# Budget

Personal finance analysis over bank CSV exports: load raw statements, categorize and
review transactions, and visualize monthly/annual spending in a Streamlit dashboard.

Pipeline: **RAW → GENERATED → EDITED**. Raw files are read-only and never modified.

Every load re-reads raw, re-applies the keyword rules, and layers your edits back on top.
Regenerating is therefore safe: your notes always survive, and a category you set by hand
stays put until you hand it back.

## Setup

```bash
uv sync
```

## Run the dashboard

```bash
uv run streamlit run src/app.py
```

Set your account data folder in the Settings tab (default in `budget/config.py`). It expects:

```
<data folder>/
  raw/                    # read-only bank exports, named YYYY.MM_<account>.csv
  generated/
    transactions.csv      # derived: auto-categorized, rebuilt on every load
  edited/
    transactions.csv      # your overlay: only rows you gave a note or a manual category
```

## Run tests

```bash
uv run pytest
```

## Layout

```
src/
  app.py                 Streamlit dashboard (presentation only)
  budget/
    config.py            colors, caps, disclaimer, data paths
    schema.py            column set + stable transaction ids
    money.py             Decimal helper
    io/                  loader (raw), store (generated + edited overlay)
    categorization/      keyword-based categorize()
    analysis/            cleaning, filtering, aggregations, build_dataset pipeline
    viz/                 matplotlib figure builders
tests/                   pytest suite
```

Educational purposes only. This is not investment or financial advice. Consult with a
licensed professional.
