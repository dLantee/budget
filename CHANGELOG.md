# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Current-month progress chart (Details tab): cumulative spend for a selected category by
  day, with toggleable trend (per-day average across all months with data for that day), cap,
  and month-end prediction.
- Stable transaction `id` (content hash of the raw fields), so edits can be matched across
  a regeneration. See `budget/schema.py`.
- `generated/` layer: the auto-categorized dataset, rebuilt from raw on every load.
- `category_source` (`auto`/`manual`): regeneration only recategorizes `auto` rows. Set a row
  back to `auto` in the table to hand it back to the keyword rules.
- Details tab now holds the filter builder and the transaction table (merged in from
  Review & Edit); the filtered rows drive every chart and summary tile.
- "Show Ignore rows" toggle, so bank noise and reversal pairs can be audited.
- Per-category `in_charts` setting: keeps a category out of the per-category charts without
  affecting the money math. Off by default for Ignore, Savings and Utilities.
- `$200` light-gray sub-guide-lines on the charts (the step doubles on large axes).
- Cap lines on the Annual charts: a dotted red line per capped category on the monthly trend,
  and `months × cap` on the category-over-year chart.

### Changed
- **Regeneration is no longer destructive.** It re-reads raw and re-applies the keyword rules
  while preserving notes and manual categories, so the confirmation checkbox is gone.
- `edited/` is now a single `transactions.csv` **overlay** holding only rows the user gave a
  note or a manual category — not a full snapshot.
- Summary tiles are now Income / Spending / Utilities / Savings / Leftover.
  `Spending` is discretionary only (excludes Savings and Utilities) and
  `Leftover = Income − Spending − Utilities − Savings`, which equals the old net savings.
- Reversal pairs are marked `Ignore` instead of being dropped: same totals, but the rows stay
  visible and a false positive can be overridden.
- The Details tab has no Month dropdown; the Date filter is the only time control and the
  focus month is the latest in range.
- Annual charts now respect the selected year (they previously plotted every month).
- Filter text is matched literally rather than as a regex.

### Removed
- The pie charts, and the unused `cap_status_bar`.
- `io/exporter.py` and the per-month files in `edited/` (replaced by `io/store.py` + overlay).
- `net_savings` (superseded by `leftover`), and the destructive `rebuild_dataset`.

## [0.2.0] - 2026-07-15

### Added
- Streamlit dashboard (`src/app.py`) with Details, Annual, and Review & Edit tabs.
- Income and net-savings figures (income = credits minus `Ignore`).
- Reversal cleaning: drops in-full debit/credit pairs (same description + amount).
- Category × month pivot table and a category-over-year chart.
- CSV export/download of the current dataset from the app.
- Settings tab: edit categories (add/remove), colors, caps, keywords, and data folders,
  persisted to a gitignored `user_settings.json`, with a "Rebuild from raw" action.

### Changed
- Restructured `src/` into a layered `budget` package (io/categorization/analysis/viz).
- Categories/colors/caps/keywords are now user settings (config.py holds the defaults).
- Renamed functions to be generic (`load_transactions`, `export_transactions`, …).
- Incoming e-transfers are no longer `Ignore` (they can be income received).
- Renamed the raw data folder `_raw` → `raw`.

### Removed
- `annual_budget.ipynb` (logic migrated into the package).

## [0.1.0] - 2026-07-15

### Added
- TD account CSV loader (`src/data_loader.py`).
- Best-effort spend categorization (`src/categorizer.py`) with a `category` column.
- Blank `notes` column for manual annotations.
- Per-file export to `edited/` (`src/exporter.py`), preserving original filenames.
- `combine_edited_transactions()` to merge per-month `edited/` files into one.
- Per-month pie charts of spending by category in `annual_budget.ipynb`.
- Average-monthly-spend-by-category bar chart, with a current-month marker.
- Per-category budget caps with over/near-limit marking.
- `pyproject.toml` / `uv.lock` project setup with `pytest`.

### Changed
- Export skips files that already exist, so manual edits aren't overwritten.
- `Ignore`-category rows are excluded from exported files.
- Pie chart category colors are now fixed (not rank-based) and show dollar amounts
  instead of percentages.
- Inter-account transfers (e-transfers, credit card payments) now categorize as
  `Ignore` instead of `Misc`.
- Renamed `budget.ipynb` to `annual_budget.ipynb`.

### Fixed
- Filename parsing updated for the `YYYY.MM_<account>.csv` naming convention.
