# CLAUDE.md - finance/budget analysis

Guidance for Claude Code when working in this repo.

## Project
Personal finance app (Python + Streamlit) that parses bank CSV exports, categorizes
transactions, and visualizes monthly/annual spending.

## Data flow
`raw/` → `generated/transactions.csv` → `edited/transactions.csv` (overlay) → dashboard.

Every load re-reads raw, assigns a stable `id` per row (`budget/schema.py`), applies
keyword rules, marks reversal pairs `Ignore`, writes the `generated/` cache, then layers
the user's overlay (rows with a note or manual category) on top.
- Regeneration is non-destructive — just a cache drop. Notes and rows with
  `category_source == "manual"` always survive.
- Cleaning never drops rows; non-spending items are categorized `Ignore` and filtered at
  query time, so false positives stay visible and correctable.
- `id` derives from raw fields only — never `category` (must survive recategorization)
  or `balance` (a restatement would churn every id).

## User workflow
1. Drop bank CSVs in `raw/` (named `YYYY.MM_<account>.csv`).
2. Review/edit categories & notes in the "Details (month)" tab — filtered rows drive
   every chart and summary tile.
3. Save changes → writes to the `edited/` overlay.
4. Edit categories/colors/caps/keywords in Settings, then "Regenerate from raw"
   (edits are preserved).

## Stack
Python 3.11+ · pandas/numpy · scipy (optional, trend spline only) · matplotlib ·
Streamlit · `uv` for packages. Storage is CSV files — no database.

## Financial & domain rules
- Currency: `Decimal` or `.round(2)` only — never raw floats.
- Dates: ISO 8601 (`YYYY-MM-DD`).
- Every financial report/forecast/dashboard output must include: *"Educational purposes
  only. This is not investment or financial advice. Consult with a licensed professional."*
- Use explicit finance terms (`cost_basis`, `realized_gains`, `outflow`, `FIRE_number`, etc.).

## Coding style
- Separate business logic (calculators/parsers) from Streamlit views.
- Google-style docstrings on calculation functions, stating the formula/assumptions.
- Comments only when non-obvious; don't restate what the docstring already says.
- Handle missing market data (e.g. `yfinance` timeouts) with a clear UI warning, not a crash.

## Development workflow
- Write tests for money math (worked examples) before building UI/calc changes.
- Run `uv run pytest` before finalizing a feature.
- Never mutate raw data sources.

## Categorization
`budget/categorization/categorizer.py` does best-effort keyword matching — not
authoritative, review before relying on it for reporting.

- **Grocery** — Save-On-Foods, Safeway, T&T, No Frills, Fresh St. Market, 7-Eleven, Costco.
- **Travel** — Airbnb, flights, hotels/motels, Air Canada, Booking.com, BC Ferries, duty-free.
- **Transportation** — bus/skytrain, gas stations (Shell, Chevron, Petro-Canada, Esso,
  Centex), parking (Impark, Parkmobile), Compass card, ICBC.
- **Shopping** — clothes, gear, furniture/electronics (Amazon, Canadian Tire, London Drugs,
  Shoppers Drug Mart, hardware stores).
- **DineOut** — restaurants, fast food, UberEats, pubs, cafes, breweries (Tim Hortons,
  Square "SQ *", Toast "TST-").
- **Education** — course fees, tuition (Udemy, Coursera).
- **Entertainment** — cinema, concerts, streaming (Netflix, Disney+, Spotify, Crunchyroll,
  Cineplex, Prime Video).
- **Utilities** — recurring home bills (e.g. "B.C. HYDRO-PAP").
- **Savings** — transfers into savings/investment accounts (e.g. "TFS", "TD MHA PPP").
- **Ignore** — bank-internal noise: transfers, fee rebates ("PTS TO", "MONTHLY ACCOUNT
  FEE", "ACCT BAL REBATE").
- **Misc** — undetermined, plus non-spend transactions with no other home (e-transfers,
  credit card bill payments, payroll deposits).

Three categories get special treatment in `budget/config.py`: `Ignore` is excluded from
every total; `Savings`/`Utilities` are real money out but get their own summary tiles, so
they're excluded from `spending()` and hidden from per-category charts by default.

    outflows = spending + utilities + savings
    leftover = income - outflows

## Changelog
Keep entries short; explain details only when necessary.

## Avoid
- Never commit API keys, Plaid credentials, or DB secrets.
- Don't invent financial logic — ask the user for exact formulas if the spec is silent.
