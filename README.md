# Budget

Personal finance analysis over bank CSV exports: load raw statements, categorize and
review transactions, and visualize monthly/annual spending in a Streamlit dashboard.

Pipeline: **RAW → EDITED → VISUALIZATION**. Raw files are read-only and never modified.

## Setup

```bash
uv sync
```

## Run the dashboard

```bash
uv run streamlit run src/app.py
```

Set your account data folder in the sidebar (default in `budget/config.py`). It expects:

```
<data folder>/
  raw/       # read-only bank exports, named YYYY.MM_<account>.csv
  edited/    # generated, editable review copies (category + notes)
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
    config.py            colors, caps, disclaimer, default data paths
    money.py             Decimal helper
    io/                  loader (raw), exporter (edited layer)
    categorization/      keyword-based categorize()
    analysis/            cleaning, aggregations, build_dataset pipeline
    viz/                 matplotlib figure builders
tests/                   pytest suite
```

Educational purposes only. This is not investment or financial advice. Consult with a
licensed professional.
