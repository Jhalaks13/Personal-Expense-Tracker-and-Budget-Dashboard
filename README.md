# Personal Expense Tracker and Budget Dashboard

An end-to-end data analytics engineering project combining **Python (pandas)** for data cleaning and rule-based categorisation, **Oracle SQL** for relational database modeling and analytical views, **PL/SQL** for automated monthly budget breach detection, and **Streamlit + Plotly** for an interactive web analytics dashboard.

---

## 1. Project Overview

Personal financial exports from banks, UPI apps, and cards frequently suffer from duplicate records, ambiguous merchant descriptions, missing fields, mixed date boundaries, and refunds recorded alongside purchases. This project transforms raw synthetic Indian Rupee (`INR`) transaction logs (`1,000` raw records across FY 2025) into a reconciled relational database and an interactive Streamlit web dashboard.

### Problem Statement & Objectives
- **Problem:** Raw transaction exports cannot be reliably aggregated into monthly budgets without cleaning duplicates, isolating invalid entries, separating refunds from gross spending, and tracking uncategorised items. (See [problem_statement.md](documentation/problem_statement.md))
- **Objectives:**
  1. Preserve raw files untouched while cleaning, deduplicating, and categorising transactions in Python.
  2. Enforce relational data integrity in Oracle (`PK`, `FK`, `NOT NULL`, `UNIQUE`, `CHECK` constraints).
  3. Automate monthly budget vs actual validation and breach logging via a reusable PL/SQL stored procedure.
  4. Deliver an interactive, tested **Streamlit & Plotly** dashboard featuring executive KPI cards, trend and distribution charts, multi-select filters, category drill-down, and searchable transaction exports.

---

## 2. Tech Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Data Generation & ETL** | Python 3.14, `pandas`, `unittest` | Synthetic dataset creation, validation, deduplication, keyword categorisation, and monthly reconciliation |
| **Database & Views** | Oracle SQL (`12c+` syntax) | Normalized tables, SQL Developer staging import, analytical queries, and reporting views |
| **Business Rules Engine** | Oracle PL/SQL | `CHECK_MONTHLY_BUDGET` stored procedure for idempotent budget checks and breach alerts |
| **Interactive Dashboard** | Python **Streamlit** & **Plotly** | Responsive web UI with KPI cards, interactive Plotly charts, filters, drill-down, and CSV export |

---

## 3. Architecture

```text
[1. Raw CSVs: data/raw/expenses.csv & monthly_budgets.csv]
                         │
                         ▼
[2. Python ETL & Categorisation (python/data_cleaning.py, expense_categorization.py)]
    • Deduplicate exact & content rows -> duplicate_report.csv
    • Standardise dates (YYYY-MM-DD), positive amounts, transaction_type
    • Impute missing text fields & isolate invalid rows -> data_quality_report.csv
    • Word-boundary keyword rules -> cleaned_expenses.csv & monthly_expense_summary.csv
                         │
         ┌───────────────┴───────────────┐
         ▼                               ▼
[3. Oracle SQL & PL/SQL]        [4. Streamlit + Plotly Dashboard]
 • SQL Developer staging load    • Reads cleaned_expenses.csv & monthly_budgets.csv
 • CATEGORIES, MONTHLY_BUDGETS,  • dashboard/dashboard_utils.py (tested KPI & breach engine)
   EXPENSES + Reporting Views    • dashboard/app.py (6 KPIs, 5 Plotly charts, filters,
 • CHECK_MONTHLY_BUDGET ->         category drill-down, searchable transaction explorer)
   BUDGET_STATUS
```

---

## 4. Folder Structure

```text
Personal-Expense-Tracker-and-Budget-Dashboard/
├── .gitignore
├── README.md
├── requirements.txt
├── dashboard/
│   ├── README.md                     # Dashboard features & local run guide
│   ├── app.py                        # Streamlit + Plotly interactive web app
│   └── dashboard_utils.py            # Shared filtering, KPI & breach helpers
├── data/
│   ├── processed/
│   │   ├── cleaned_expenses.csv        # 985 cleaned, deduplicated, categorised rows
│   │   ├── data_quality_report.csv     # Audit log of scans, imputations & checks
│   │   ├── duplicate_report.csv        # 15 removed duplicates (8 exact, 7 content)
│   │   └── monthly_expense_summary.csv # 12-month gross/refund/net reconciliation
│   └── raw/
│       ├── expenses.csv                # 1,000 synthetic raw transactions (untouched)
│       └── monthly_budgets.csv         # 108 monthly category-wise budget targets
├── documentation/
│   ├── data_dictionary.md              # Schemas across CSV, Oracle & PL/SQL
│   ├── dataset_summary.md             # Raw dataset validation summary
│   ├── demo_script.md                # 3–5 minute internship presentation script
│   ├── kpi_definitions.md              # Formulas and financial business rules
│   └── problem_statement.md            # Business problem & objectives
├── oracle/
│   ├── 01_create_tables.sql            # Core & SQL Developer staging DDL
│   ├── 02_insert_data.sql              # Category seeding & FK-mapped data load
│   ├── 03_queries.sql                  # Analytical queries & validation suite
│   ├── 04_views.sql                    # Summary, category, budget & detail views
│   └── 05_budget_check.sql             # BUDGET_STATUS + CHECK_MONTHLY_BUDGET + tests
├── python/
│   ├── data_cleaning.py                # Validation, deduplication & reconciliation
│   ├── expense_categorization.py       # Word-boundary keyword rules
│   └── generate_dataset.py             # Reproducible synthetic data generator (seed=42)
├── reports/
│   └── final_data_quality_audit.md     # End-to-end audit, edge cases & test results
└── tests/
    ├── test_dashboard_utils.py         # 6 dashboard KPI & Streamlit AppTest tests
    └── test_python_pipeline.py         # 9 Python ETL & edge-case tests
```

---

## 5. Dataset, Cleaning & Categorisation Methodology

### Synthetic Dataset (`python/generate_dataset.py`)
- **`data/raw/expenses.csv` (`1,000` rows):** Covers `2025-01-01` to `2025-12-31` in Indian Rupees (`INR`), featuring realistic Indian merchants (`Swiggy`, `Zomato`, `Amazon India`, `Flipkart`, `Uber India`, `IRCTC`, `Tata Power`, `Apollo Pharmacy`, `Udemy`, `BookMyShow`, `NoBroker Pay`, etc.) across `UPI`, `Debit Card`, `Credit Card`, and `Cash`.
- **`data/raw/monthly_budgets.csv` (`108` rows):** `12` months × `9` budgeted categories (`Rent`, `Food`, `Shopping`, `Travel`, `Utilities`, `Entertainment`, `Healthcare`, `Education`, `Others`).
- **Intentional Raw Edge Cases Preserved:** `15` duplicates (`8` exact full-row + `7` content-only), `40` refunds, `50` `Uncategorised` items, `18` missing text fields (`description`: `5`, `payment_method`: `5`, `merchant`: `8`), and transactions on the `1st` and `last day` of all `12` months.

### Data Cleaning (`python/data_cleaning.py`)
1. **Read-Only Raw Policy:** Raw files are never modified; all outputs go to `data/processed/`.
2. **Duplicate Detection:** Removes `8` exact duplicates and `7` content-identical duplicates (with differing IDs), writing all `15` removed rows with `kept_transaction_id` to `duplicate_report.csv`.
3. **Standardisation & Isolation:** Parses dates to `YYYY-MM-DD`, validates positive numeric amounts (`> 0`), normalises `transaction_type` (`Expense` / `Refund`), validates `payment_method` (mapping missing/unknown to `'Unknown'`), and fills blank `description`/`merchant` with `'No Description'` / `'Unknown Merchant'`. Invalid records are isolated rather than silently dropped.
4. **Refund Rule:** Refund amounts remain positive (`> 0`) and are subtracted from gross expenses via `transaction_type = 'Refund'`.

### Keyword Categorisation (`python/expense_categorization.py`)
- Uses ordered **word-boundary (`\b...\b`) keyword rules** across `merchant` + `description` (preventing false substring collisions such as `jio` inside `Ajio` or `cab` inside `cables`).
- Unmatched records are assigned `'Uncategorised'` for transparent review (`50` transactions preserved).

---

## 6. Oracle SQL, PL/SQL & Streamlit Dashboard Design

- **Oracle Schema ([01_create_tables.sql](oracle/01_create_tables.sql)):** `CATEGORIES`, `MONTHLY_BUDGETS`, and `EXPENSES` with `PK`, `FK`, `NOT NULL`, `UNIQUE`, and `CHECK` constraints, plus staging tables (`STG_EXPENSES`, `STG_MONTHLY_BUDGETS`) for SQL Developer's *Import Data* wizard ([02_insert_data.sql](oracle/02_insert_data.sql)).
- **Reporting Views ([04_views.sql](oracle/04_views.sql)):** `VW_MONTHLY_EXPENSE_SUMMARY`, `VW_CATEGORY_SPENDING`, `VW_BUDGET_VS_ACTUAL`, and `VW_EXPENSES_DETAIL`.
- **PL/SQL Budget Monitoring ([05_budget_check.sql](oracle/05_budget_check.sql)):** Creates `BUDGET_STATUS` and `CHECK_MONTHLY_BUDGET(p_budget_month)`, which validates month format (`-20001`), verifies budget existence (`-20002`), deletes prior status rows for idempotent reruns, computes `actual_spending = gross_expense - total_refunds` cleanly even for zero-transaction categories (`NVL`), and flags `'WITHIN BUDGET'` vs `'BUDGET EXCEEDED'`.
- **Streamlit + Plotly Dashboard (`dashboard/`):**
  - **6 KPI Cards:** Total Expenses, Total Refunds, Net Spending, Total Budget, Remaining Budget, Budget Breaches.
  - **5 Interactive Plotly Charts:** Monthly Spending Trend vs Budget (line), Category-wise Net Spending (donut), Budget vs Actual Net Spending (grouped bar with breach color coding), Payment Method Distribution (pie), and Monthly Expense Comparison (grouped column).
  - **Filters & Drill-Down:** Sidebar multi-select filters (`Month`, `Category`, `Payment Method`, `Transaction Type`), category-level merchant drill-down, monthly budget breach table, searchable transaction explorer, and CSV download.

---

## 7. KPI Definitions & Quality Checks

Full formulas are documented in [kpi_definitions.md](documentation/kpi_definitions.md). Key rules:
- **Total Expenses:** `SUM(amount)` where `transaction_type = 'Expense'`
- **Refund Amount:** `SUM(amount)` where `transaction_type = 'Refund'`
- **Net Spending:** `Total Expenses - Refund Amount`
- **Remaining Budget:** `Total Budget - Net Spending`
- **Budget Breach Count:** Count of `(Month, Category)` pairs where `Net Spending > Budget Amount`

**Quality & Test Verification:**
- Executed `python -m unittest discover -s tests -v`: **`15/15` tests passed** (`9` Python ETL/edge-case tests + `6` dashboard calculation & Streamlit `AppTest` rendering tests).
- Full audit results—including live Oracle execution pending manual run—are recorded in [final_data_quality_audit.md](reports/final_data_quality_audit.md).

---

## 8. Verified Insights (From Cleaned Python Dataset — FY 2025)

*The metrics below are directly observed from `data/processed/cleaned_expenses.csv`, `data/processed/monthly_expense_summary.csv`, and `data/raw/monthly_budgets.csv`:*
- **Annual Cash Outflow:** Across `985` valid transactions (`945` Expenses, `40` Refunds), **Gross Expenses** totaled **`INR 953,782.04`**, **Refunds** totaled **`INR 31,108.36`**, yielding **`INR 922,673.68`** in **Net Spending**.
- **Top Spending Categories:** **Rent** (`INR 222,000.00`, `24.06%`), **Shopping** (`INR 200,310.49`, `21.71%`), **Food** (`INR 122,701.98`, `13.30%`), and **Travel** (`INR 121,806.07`, `13.20%`) account for **`72.27%`** of total net spending.
- **Seasonal Peaks:** **November (`2025-11`: `INR 111,817.83`)** and **October (`2025-10`: `INR 95,827.44`)** recorded the highest monthly net spend (driven by festive shopping spikes), whereas **September (`2025-09`: `INR 62,089.39`)** and **January (`2025-01`: `INR 62,370.92`)** were the lowest.
- **Dominant Payment Mode:** **UPI** handled `545` of `985` transactions (`INR 525,470.13` net), followed by **Debit Card** (`196` txns / `INR 233,779.44` net) and **Credit Card** (`185` txns / `INR 127,849.13` net).
- **Budget Breach Benchmark:** Against `INR 900,000.00` total annual budgeted allocation (`108` category-months), **`23` category-month pairs** exceeded budget limits—most frequently **Utilities** (`7` months), while **Shopping** had the largest single-month overspend (`INR 31,866.07` over budget in `2025-11`).
- **Uncategorised Visibility:** `50` transactions (`INR 70,221.60`, `7.61%` of net spending) remain flagged as `Uncategorised` for future keyword-rule expansion.

---

## 9. Setup & How to Run Locally

### 1. Python ETL, Tests & Streamlit Dashboard
```bash
# 1. Create and activate a virtual environment (recommended)
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Generate synthetic raw data (optional; already generated in data/raw/)
python python/generate_dataset.py

# 4. Run data cleaning, categorisation & reconciliation
python python/data_cleaning.py

# 5. Run all unit & dashboard tests (15 tests)
python -m unittest discover -s tests -v

# 6. Launch the interactive Streamlit dashboard
streamlit run dashboard/app.py
```

### 2. Oracle SQL & PL/SQL Setup (Oracle SQL Developer)
1. Run `oracle/01_create_tables.sql` (`F5`) to create core and staging tables.
2. In SQL Developer → **Tables** → right-click `STG_EXPENSES` → **Import Data...** → `data/processed/cleaned_expenses.csv` (Header checked, UTF-8).
3. Right-click `STG_MONTHLY_BUDGETS` → **Import Data...** → `data/raw/monthly_budgets.csv` (Header checked, UTF-8).
4. Run `oracle/02_insert_data.sql` (`F5`) to map category names to `category_id` and load `CATEGORIES`, `MONTHLY_BUDGETS`, and `EXPENSES`.
5. Run `oracle/04_views.sql` (`F5`) to create analytical views, then run `oracle/03_queries.sql` to inspect KPIs and validation checks (`V1`–`V7`).
6. Run `oracle/05_budget_check.sql` (`F5` with `SET SERVEROUTPUT ON;`) to create `BUDGET_STATUS`, compile `CHECK_MONTHLY_BUDGET`, execute sample checks, and run the synthetic `'2099-01'` validation block.

---

## 10. Dashboard Screenshots & Demo Video

*Run `streamlit run dashboard/app.py` to capture live screenshots and save them in `reports/`:*
- **Dashboard Overview Screenshot:** `<!-- Add reports/dashboard_overview.png after launching Streamlit -->`
- **Category Drill-Down Screenshot:** `<!-- Add reports/dashboard_drilldown.png after launching Streamlit -->`
- **Demo Video Walkthrough:** `<!-- Add YouTube / Loom / MP4 link here -->`

---

## 11. Limitations & Future Improvements

### Current Limitations
- **Synthetic Data:** Transactions are synthetically generated (`RANDOM_SEED = 42`) to model realistic Indian spending patterns and edge cases without exposing personal financial data.
- **Pending Live Oracle Execution:** Python processing, unit tests, and the Streamlit dashboard (`15/15` tests) have been executed and verified locally; live Oracle SQL and PL/SQL execution must be completed manually on an environment with Oracle Database installed.
- **CSV-to-Oracle Staging Bridge:** Loading uses SQL Developer's *Import Data* wizard rather than an automated Python `oracledb` loader.

### Future Improvements
- Connect the Streamlit dashboard directly to Oracle views (`VW_EXPENSES_DETAIL`, `BUDGET_STATUS`) or add an automated `oracledb` loader script (`with .env credentials`).
- Expand keyword rules in `python/expense_categorization.py` using the `50` `Uncategorised` merchants/narrations.
- Add multi-year date support and recurring-subscription detection.
