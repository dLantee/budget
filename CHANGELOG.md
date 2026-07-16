# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- TD account CSV loader (`src/data_loader.py`).
- Best-effort spend categorization (`src/categorizer.py`) with a `category` column.
- Blank `notes` column for manual annotations.
- Per-file export to `edited/` (`src/exporter.py`), preserving original filenames.
- `combine_edited_transactions()` to merge per-month `edited/` files into one.
- Per-month pie charts of spending by category in `budget.ipynb`.
- `pyproject.toml` / `uv.lock` project setup with `pytest`.

### Changed
- Export skips files that already exist, so manual edits aren't overwritten.
- `Ignore`-category rows are excluded from exported files.
- Pie chart category colors are now fixed (not rank-based) and show dollar amounts
  instead of percentages.

### Fixed
- Filename parsing updated for the `YYYY.MM_<account>.csv` naming convention.
