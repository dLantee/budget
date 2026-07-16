# CLAUDE.md - finance/budget analysis

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

# Project Overview
This project is a Personal Finance and Portfolio Management application built using Python,
Streamlit, and SQLite. It tracks income, expenses, investments,
and provides automated financial forecasting.

# User workflow
1. **Download** your bank account CSV files (e.g., from TD, RBC, etc.) and place them in the `raw/` folder.
2. **Review Data**
   - Go to the "Review & Edit" tab
   - Apply filter to see the data you want to review (e.g., by month, category, or account).
   - Edit transaction categories that failed categorization, add notes, and export the modified dataset.
   - You may update Settings (categories, colors, caps, keywords, and data folders) in the Settings tab.
   - Remove records that are irrelevant to your spending analysis (e.g., account transfers, fee rebates).
3. **Save Edited Data**
   - Update CSV files in the `edited/` folder and use the "Rebuild from raw" action in the Settings tab to refresh the dataset.
4. **Reload the Streamlit dashboard** to view updated financial data, visualizations, and reports.

# Technology Stack
- **Languages:** Python 3.11+, TypeScript
- **Database:** SQLite
- **Core Libraries:** 
  - `pandas`, `numpy` (for data manipulation)
  - `yfinance` (for market data)
  - `scipy`, `scikit-learn` (for forecasting and risk analysis)
  - `pydantic` (for data validation and schema safety)
- **UI Framework:** Streamlit
- **Package Manager:** `uv`

# Financial & Domain Constraints
1. **Money Math:** ALWAYS use `Decimal` or rigorous roundings (e.g., `.round(2)`) for any currency operations. Never use raw floating-point numbers for financial displays to avoid precision errors.
2. **Date Standards:** ALWAYS use ISO 8601 (`YYYY-MM-DD`) formatting for dates.
3. **Compliance & Disclaimers:** Every financial report, forecast, or dashboard output MUST include the following disclaimer: 
   *"Educational purposes only. This is not investment or financial advice. Consult with a licensed professional."*
4. **Terminology:** Use explicit finance domain terms (e.g., `cost_basis`, `realized_gains`, `credit_utilization`, `outflow`, `FIRE_number`).

# Coding Style Preferences
- **Error Handling:** Gracefully handle missing market data (e.g., when `yfinance` has a timeout) with clear UI warnings.
- **Documentation:** Every function that performs calculations requires a docstring stating the formula and assumptions. Use Google-style docstrings for all functions and classes, but keep them concise.
- **Modularity:** Separate business logic (calculators, parsers) from the presentation layer (Streamlit views).
- **Comments:** Keep comments short, relevant, and avoid redundant explanations. Use docstrings for detailed explanations.

# Development Workflow
1. **Test First:** Write tests for money math using known, worked examples before building any UI or modifying calculations.
2. **Run Tests:** Always execute tests using the command `uv run pytest` before finalizing a feature.
3. **Data Integrity:** Never overwrite or mutate raw data sources (like uploaded CSVs).

# How to categorize budget items
When you need to categorize records use the following categories:
- Grocery: Grocery shop buying, Costco (e.g. Save-On-Foods, Safeway, T&T Supermarket, No Frills, Fresh St. Market, 7-Eleven).
- Travel: All travel related cost like airbnb, flight tickets, hotels, motels (e.g. Air Canada, Booking.com, BC Ferries, airport duty-free).
- Transportation: bus tickets, skytrain tickets, gas station, parking fees (e.g. Shell, Chevron, Petro-Canada, Esso, Centex, Impark, Parkmobile, Compass card, ICBC).
- Shopping: Buying clothes, camping gears, new chair, new monitor, etc.. (e.g. Amazon, Canadian Tire, London Drugs, Shoppers Drug Mart, hardware stores).
- DineOut: Spendings in restaurants, fastfood, UberEat, pubs (e.g. Tim Hortons, Square (SQ *) and Toast (TST-) POS merchants, cafes, breweries).
- Education: Course fees, etc.. (e.g. Udemy, Coursera, tuition).
- Entertainment: cinema tickets, concert tickets, netflix, spotify, rent movie, streaming (e.g. Disney+, Crunchyroll, Cineplex, Prime Video).
- Utilities: recurring home utility bills (e.g. "B.C. HYDRO-PAP").
- Savings: transfers into savings/investment accounts (e.g. "TFS", "TD MHA PPP").
- Ignore: irrelevant transactions that shouldn't count toward spending analysis — bank-internal noise like account transfers and fee rebates (e.g. "PTS TO", "MONTHLY ACCOUNT FEE", "ACCT BAL REBATE").
- Misc: If the category cannot be determined and for the rest. Includes non-spend transactions with no home in the categories above — interac e-transfers, credit card bill payments, payroll deposits.

`src/budget/categorization/categorizer.py` implements this as a best-effort keyword match against the transaction description — not authoritative, review before relying on it for reporting.

# How to edit CHANGELOG
- Keep descriptions short and descriptive. Don't need to explain everything in details, only if it is necessary.

# Things to AVOID
- NEVER commit raw API keys, Plaid credentials, or database secrets to version control.
- DO NOT invent financial logic; ask the user for specific formulas (e.g., for ROI or tax calculations) if the spec is silent.
