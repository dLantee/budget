# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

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
