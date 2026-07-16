# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- TD account CSV loader (`src/data_loader.py`) that reads all raw monthly exports
  from a folder into a single DataFrame, with `Decimal`-safe money columns and
  per-file date-format detection.
- Best-effort spend categorization (`src/categorizer.py`) with a keyword-matched
  `category` column, using the categories defined in `CLAUDE.md` (Grocery, Travel,
  Transportation, Shopping, DineOut, Education, Entertainment, Utilities, Savings,
  Ignore, Misc).
- Blank `notes` column for manual annotations alongside `category`.
- Export step (`src/exporter.py`) that writes one reviewable CSV per raw source file
  into an `edited/` folder, preserving the original filename.
- `pyproject.toml` / `uv.lock` project setup with `pytest` as the test runner.

### Changed
- Export now skips any file that already exists in the output folder, so manual
  category corrections and notes are never overwritten by a re-run — delete a file
  to force it to be regenerated.
- Rows categorized `Ignore` (bank-internal noise: transfers, fees, rebates) are
  excluded from exported files.

### Fixed
- Filename parsing updated to match the raw export naming convention
  (`YYYY.MM_<account>.csv`).
