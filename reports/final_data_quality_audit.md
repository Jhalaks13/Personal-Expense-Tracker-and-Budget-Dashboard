# Final Data Quality & End-to-End Project Audit Report

**Project:** Personal Expense Tracker and Budget Dashboard  
**Audit Date:** 2026-12-10  
**Audit Principle:** No test is marked `PASS` unless actually executed and observed. Python ETL, KPI helpers, and Streamlit dashboard rendering were executed locally (`15/15` tests passed). Live Oracle Database is not installed/running in this local environment; therefore, live Oracle SQL and PL/SQL runtime checks are marked **`NOT EXECUTED (Manual Test Required)`** with explicit manual verification instructions.

---

## 1. Executive Summary & Environment Status

| Module | Automated / Local Verification | Live Runtime Status | Summary |
| :--- | :---: | :---: | :--- |
| **Python ETL & Categorisation** | **PASS** (`9/9` unit tests + CLI run) | **Executed** | Raw `1,000` → Cleaned `985` (`15` duplicates removed, `0` invalid rows, `12/12` months reconciled). Found and fixed `1` bug on empty input DataFrames. |
| **Oracle SQL (`01`–`04`)** | **PASS (Static & CSV Pre-Checks)** | **NOT EXECUTED** | Schema, PK/FK uniqueness, category mappings, and expected totals verified against CSVs. No live Oracle instance running locally. |
| **PL/SQL (`05_budget_check.sql`)** | **PASS (Static & Math Check)** | **NOT EXECUTED** | Procedure logic, exception handling, and `2099-01` 6-case test script reviewed. Live execution required in Oracle SQL Developer. |
| **Streamlit + Plotly Dashboard (`dashboard/`)** | **PASS** (`6/6` tests incl. `AppTest`) | **Executed** | KPIs, filters, refund exclusion, edge cases, and `dashboard/app.py` rendering verified via `unittest` + `streamlit.testing.v1.AppTest`. |

---

## 2. Python Module Audit (`generate_dataset.py`, `data_cleaning.py`, `expense_categorization.py`)

**Commands Executed:**
- `python -m unittest discover -s tests -v` (`9` tests, `0.313s` → **OK**)
- `python python/data_cleaning.py` (CLI reconciliation run → **exit code 0**)

| Test / Check | Expected Result | Actual Observed Result | Status |
| :--- | :--- | :--- | :---: |
| Raw dataset integrity (`data/raw/expenses.csv`) | `1,000` rows, `2025-01-01` to `2025-12-31`, `amount > 0`, `18` text blanks | `1,000` rows (`960` Expense, `40` Refund), all `> 0`, `description`: `5`, `payment_method`: `5`, `merchant`: `8` | **PASS** |
| Cleaned dataset count (`cleaned_expenses.csv`) | `985` rows (`1,000 - 15` duplicates), `0` blank fields | `985` rows (`945` Expense, `40` Refund), `0` blanks across all `9` columns | **PASS** |
| Duplicate detection & removal (`duplicate_report.csv`) | `8` Exact + `7` Content duplicates removed from cleaned output; raw untouched | `15` duplicates logged (`8` Exact, `7` Content); raw file remains `1,000` rows | **PASS** |
| Keyword categorisation (`expense_categorization.py`) | `0` misclassifications vs known categories; `50` `Uncategorised` preserved | `0` mismatches after word-boundary (`\b`) fix; `50` `Uncategorised` preserved | **PASS** |
| Refunds preservation & net math | `40` refunds with positive `amount` and `transaction_type='Refund'` subtracted from gross | `40` refunds (`INR 31,108.36`), Gross `INR 953,782.04`, Net `INR 922,673.68` | **PASS** |
| Date standardisation & invalid date isolation | `DD/MM/YYYY` → `YYYY-MM-DD`; bad dates isolated to `invalid_df` | `31/01/2025` → `2025-01-31`; `'invalid-date'` isolated (`1` row) | **PASS** |
| Invalid amounts isolation & currency parsing | `'₹1,250.50'` → `1250.5`; text/negative/`0` isolated | `1` valid (`1250.5`), `3` isolated (`T41`, `T42`, `T43`) | **PASS** |
| Month-start (`1st`) & month-end (`last day`) boundary dates | `12/12` months covered on both `1st` and last day; `2025-02-28` vs `2025-03-01` separated | `12/12` first-day and `12/12` last-day coverage verified; `2025-02` vs `2025-03` separated | **PASS** |
| Monthly reconciliation (`monthly_expense_summary.csv`) | Sum of `12` months equals cleaned totals exactly | `985` txns, Gross `953,782.04`, Refunds `31,108.36`, Net `922,673.68` | **PASS** |

---

## 3. Oracle SQL Module Audit (`oracle/01`–`04`)

### A. Static & CSV Pre-Load Checks (Executed Locally)
| Check | Expected | Observed on Processed CSVs & SQL Scripts | Status |
| :--- | :--- | :--- | :---: |
| Table structures & constraints (`01_create_tables.sql`) | PKs, FKs, `NOT NULL`, `UNIQUE`, positive `amount`/`budget_amount`, `transaction_type` CHECK | All constraints defined on `CATEGORIES`, `MONTHLY_BUDGETS`, `EXPENSES` + staging tables | **PASS (Static)** |
| `EXPENSES` PK uniqueness | `985` unique `transaction_id` values | `cleaned_expenses['transaction_id'].is_unique == True` (`985` rows) | **PASS (CSV)** |
| `MONTHLY_BUDGETS` uniqueness & coverage | `108` unique `(month, category)` rows across `12` months | `108` rows, `0` duplicate `(month, category)` pairs | **PASS (CSV)** |
| Category name → `category_id` mapping (`02_insert_data.sql`) | `100%` of expense & budget categories present in `CATEGORIES` | `10/10` expense categories and `9/9` budget categories match `CATEGORIES` | **PASS (CSV)** |
| View & query subtraction of refunds (`03_queries.sql`, `04_views.sql`) | `Expense` adds `+amount`; `Refund` adds `-amount` | Verified across `VW_MONTHLY_EXPENSE_SUMMARY`, `VW_CATEGORY_SPENDING`, `VW_BUDGET_VS_ACTUAL`, `VW_EXPENSES_DETAIL` | **PASS (Static)** |

### B. Live Oracle Execution Status
- **Live DDL/Import/Query Execution:** **`NOT EXECUTED (Manual Test Required)`** — No Oracle Database server or `sqlplus` client exists on this machine.

---

## 4. PL/SQL Module Audit (`oracle/05_budget_check.sql`)

### A. Static Logic & Math Verification
- **`BUDGET_STATUS` table:** Identity PK (`status_id`), `UNIQUE (budget_month, category_id)` (`uq_budget_status_month_cat`), `CHECK (budget_status IN ('WITHIN BUDGET', 'BUDGET EXCEEDED'))`.
- **`CHECK_MONTHLY_BUDGET` procedure:**
  - Validates `YYYY-01`..`YYYY-12` (`-20001`) and ensures budgets exist (`-20002`).
  - Deletes existing rows for `v_month` before inserting (prevents duplicate status rows on rerun).
  - Computes `actual_spending = gross_expense - total_refunds` using `NVL(SUM(...), 0)` (handles zero-transaction categories cleanly without `NO_DATA_FOUND`).
  - Flags `'BUDGET EXCEEDED'` strictly when `actual_spending > budget_amount`, and `'WITHIN BUDGET'` when `actual_spending <= budget_amount`.
- **Live PL/SQL Execution (`CHECK_MONTHLY_BUDGET` & `2099-01` Test Block):** **`NOT EXECUTED (Manual Test Required)`**.

---

## 5. Cross-Layer Reconciliation Audit

Verified expected metrics across Python CSV outputs and Streamlit dashboard calculations, benchmarked against Oracle SQL / PL/SQL queries:

| Metric (FY 2025 Unfiltered) | Python (`cleaned_expenses` / `monthly_expense_summary`) | Oracle SQL (`VW_MONTHLY_EXPENSE_SUMMARY` / `VW_BUDGET_VS_ACTUAL`) | PL/SQL (`BUDGET_STATUS` for `2025-01`..`2025-12`) | Streamlit Dashboard (`dashboard_utils.py`) | Alignment |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Total Transactions | `985` | `985` | `—` | `985` (`transaction_count`) | Aligned |
| Gross Expenses | `INR 953,782.04` | `INR 953,782.04` | `—` | `INR 953,782.04` (`total_expenses`) | Aligned |
| Total Refunds | `INR 31,108.36` | `INR 31,108.36` | `—` | `INR 31,108.36` (`total_refunds`) | Aligned |
| Net Spending (All 10 Categories) | `INR 922,673.68` | `INR 922,673.68` | `—` | `INR 922,673.68` (`net_spending`) | Aligned |
| Net Spending (9 Budgeted Categories) | `INR 852,452.08` | `INR 852,452.08` | `INR 852,452.08` | `INR 852,452.08` (budgeted categories) | Aligned |
| Total Budget (`108` rows) | `INR 900,000.00` | `INR 900,000.00` | `INR 900,000.00` | `INR 900,000.00` (`total_budget`) | Aligned |
| Budget Breaches (`2025` total / `2025-10`) | `—` | `23` / `2` (`BREACHED`) | `23` / `2` (`BUDGET EXCEEDED`) | `23` / `2` (`budget_breaches`) | Aligned |

**Reconciliation Notes Discovered:**
1. **`Remaining Budget` Scope Difference (`-22,673.68` vs `+47,547.92`):** `Uncategorised` (`INR 70,221.60`) has no budget row in `monthly_budgets.csv`. Thus `Total Budget - Net Spending` across all `10` categories equals `-INR 22,673.68`, whereas budgeted-only views (`VW_BUDGET_VS_ACTUAL`, `BUDGET_STATUS`, and `remaining_budget_budgeted_only` in `dashboard_utils.py`) equal `+INR 47,547.92`. Both values are displayed transparently in the Remaining Budget KPI card.
2. **Status Label Naming:** `VW_BUDGET_VS_ACTUAL` (`04_views.sql`) uses 3 tiers (`OK`, `WARNING`, `BREACHED`), while `BUDGET_STATUS` (`05_budget_check.sql`) uses 2 tiers (`WITHIN BUDGET`, `BUDGET EXCEEDED`). Both trigger breach at the exact same threshold (`actual > budget`, `23` rows).

---

## 6. Streamlit & Plotly Dashboard Audit (`dashboard/`, `tests/test_dashboard_utils.py`)

- **Executed Tests (`6/6` Passed):**
  - Full FY 2025 KPI reconciliation (`total_expenses = 953782.04`, `total_refunds = 31108.36`, `net_spending = 922673.68`, `total_budget = 900000.00`, `remaining_budget = -22673.68`, `budget_breaches = 23`).
  - `2025-10` filter verification (`net_spending = 95827.44`, `total_budget = 77500.00`, `budget_breaches = 2`).
  - Refund-only filter check (`total_expenses == 0.00`, `total_refunds == 31108.36`, `net_spending == -31108.36`, `budget_breaches == 0`).
  - Edge cases (`refund > expense` = `-500.00` net, `actual == budget` = `0` breaches).
  - Aggregation & drill-down helpers (`12` monthly rows, `10` categories, `5` payment methods, `359` Food rows).
  - End-to-end `streamlit.testing.v1.AppTest` execution of `dashboard/app.py` (`0` exceptions, `0` errors).
- **Filter Behavior Note:** Because budgets are defined per `(Month, Category)`, filtering by `Transaction Type` or `Payment Method` adjusts expenses/refunds while preserving allocated budgets for the selected months and categories. When `Transaction Type = ["Refund"]`, `Payment Method Distribution` safely switches to `total_refunds` so Plotly pie charts never fail on negative net values.

---

## 7. Edge Cases Matrix

| Edge Case | Python (`data_cleaning.py`) | Oracle SQL (`04_views.sql`) | PL/SQL (`05_budget_check.sql`) | Streamlit (`dashboard_utils.py`) |
| :--- | :--- | :--- | :--- | :--- |
| **Refund > Expenses in a category** | **PASS (Executed):** `test_refund_greater_than_expenses_in_category` (`300 - 800 = -500` net) | **Designed (Manual Test):** `net_actual_spent = -500`, `budget_status = 'OK'` | **Designed (Manual Test):** `v_actual_spending = -500`, `'WITHIN BUDGET'` | **PASS (Executed):** `net_spending = -500`, `budget_breaches = 0` |
| **Zero-spending month** | **PASS (Executed after fix):** `test_zero_spending_month_and_empty_dataframe` returns empty summary cleanly | **Designed (Manual Test):** `VW_BUDGET_VS_ACTUAL` keeps budget rows with `0` spend (`VW_MONTHLY_EXPENSE_SUMMARY` omits empty months) | **Designed (Manual Test):** `NVL(SUM(...), 0)` sets `actual = 0`, `'WITHIN BUDGET'` (tested in `'2099-01'` case 5) | **PASS (Executed):** `0` spend rows keep `total_budget` intact without crashes |
| **Missing category** | **PASS (Executed):** Keyword rules infer category or assign `'Uncategorised'` | **Designed (Manual Test):** Mapped to `Uncategorised` in `CATEGORIES` | **Designed (Manual Test):** Excluded from `MONTHLY_BUDGETS` breach loop | **PASS (Executed):** Tracked in `'Uncategorised'`; excluded from `budget_breaches` |
| **Duplicate transaction** | **PASS (Executed):** `8` exact + `7` content duplicates removed & logged | **Designed (Manual Test):** `pk_expenses` + `uq_budget_month_category` reject duplicates | **Designed (Manual Test):** `DELETE` + `uq_budget_status_month_cat` prevent rerun duplicates | **PASS (Executed):** Reads deduplicated `cleaned_expenses.csv` (`985` rows) |
| **Last-day & first-day transactions** | **PASS (Executed):** `12/12` months `1st` & last day preserved; `2025-02-28` vs `2025-03-01` separated | **Designed (Manual Test):** `TO_CHAR(transaction_date, 'YYYY-MM')` groups `28/29/30/31` accurately | **Designed (Manual Test):** `TO_CHAR(e.transaction_date, 'YYYY-MM') = v_month` | **PASS (Executed):** Grouped by canonical `month` (`YYYY-MM`) |
| **Spending == Budget** | **N/A** (budget comparison is in SQL/PLSQL/Dashboard) | **Designed (Manual Test):** `net_actual_spent > budget_amount` is False → `'WARNING'` (`>= 80%`) | **Designed (Manual Test):** `'2099-01'` Case 3: `5000 = 5000` → `remaining = 0`, `'WITHIN BUDGET'` | **PASS (Executed):** `5000 == 5000` → `remaining = 0`, `budget_breaches = 0` |

---

## 8. Errors Found, Fixes Applied & Limitations

### Errors Found & Fixed During Testing
1. **Keyword Substring Collisions (`python/expense_categorization.py` — Fixed Earlier):**
   - *Error:* Naive substring matching (`keyword in text`) matched `"jio"` inside `"Ajio"`, `"cab"` inside `"cables"`, and `"rent"` inside `"rental"` (`41` misclassifications).
   - *Fix:* Switched to word-boundary regex matching (`re.search(rf"\b{re.escape(keyword)}\b", combined_text)`) and ordered specific phrases before generic keywords. Result: `0` mismatches.
2. **Pandas Series `None` vs `NaN` Validation Bug (`python/data_cleaning.py` — Fixed Earlier):**
   - *Error:* `is None` missed `np.nan` in numeric/date series, allowing invalid date/amount rows through (`2` test failures).
   - *Fix:* Replaced `is None` with `pd.isna(...)`.
3. **Empty Input DataFrame `KeyError` (`python/data_cleaning.py` — Found & Fixed During This Audit):**
   - *Error:* Running `clean_and_validate_dataframe` on a `0`-row DataFrame (zero-spending month edge case) raised `KeyError: 'description'` because `pd.Series([], index=...)` defaulted to `dtype=object` instead of `bool`.
   - *Fix:* Explicitly set `dtype=bool` on `is_invalid` in [data_cleaning.py](file:///c:/Users/ASUS/Desktop/expense/Personal-Expense-Tracker-and-Budget-Dashboard/python/data_cleaning.py#L221-L223). Re-ran `python -m unittest discover -s tests -v`: **`9/9` passed**.

### Known Limitations
1. **No Live Oracle Database Locally:** Oracle SQL and PL/SQL syntax and math were reviewed statically and cross-checked against CSVs, not executed against an Oracle engine.
2. **No Live Python-to-Oracle Loader (`oracledb`) Yet:** Data transfer to Oracle uses SQL Developer's CSV Import Data + staging tables (`STG_EXPENSES`, `STG_MONTHLY_BUDGETS`), while the Streamlit dashboard reads directly from `data/processed/cleaned_expenses.csv` and `data/raw/monthly_budgets.csv`.

---

## 9. Manual Tests You Must Perform

### A. Oracle SQL & PL/SQL Manual Tests (in Oracle SQL Developer)
1. Run [01_create_tables.sql](file:///c:/Users/ASUS/Desktop/expense/Personal-Expense-Tracker-and-Budget-Dashboard/oracle/01_create_tables.sql) (`F5`) → confirm all `5` tables (`CATEGORIES`, `MONTHLY_BUDGETS`, `EXPENSES`, `STG_EXPENSES`, `STG_MONTHLY_BUDGETS`) create with zero errors.
2. Import [cleaned_expenses.csv](file:///c:/Users/ASUS/Desktop/expense/Personal-Expense-Tracker-and-Budget-Dashboard/data/processed/cleaned_expenses.csv) into `STG_EXPENSES` (`985` rows) and [monthly_budgets.csv](file:///c:/Users/ASUS/Desktop/expense/Personal-Expense-Tracker-and-Budget-Dashboard/data/raw/monthly_budgets.csv) into `STG_MONTHLY_BUDGETS` (`108` rows).
3. Run [02_insert_data.sql](file:///c:/Users/ASUS/Desktop/expense/Personal-Expense-Tracker-and-Budget-Dashboard/oracle/02_insert_data.sql) (`F5`) → confirm `EXPENSES = 985`, `MONTHLY_BUDGETS = 108`, `CATEGORIES = 10`, and `0` unmapped staging rows.
4. Run [04_views.sql](file:///c:/Users/ASUS/Desktop/expense/Personal-Expense-Tracker-and-Budget-Dashboard/oracle/04_views.sql), then run **Part B (Validation Queries V1–V7)** in [03_queries.sql](file:///c:/Users/ASUS/Desktop/expense/Personal-Expense-Tracker-and-Budget-Dashboard/oracle/03_queries.sql):
   - Confirm `V1`–`V4` return `0` rows.
   - Confirm `V6` returns `total_rows = 985`, `gross_total = 953782.04`, `refund_total = 31108.36`, `net_total = 922673.68`, `refund_reconciliation_diff = 0`.
5. Run [05_budget_check.sql](file:///c:/Users/ASUS/Desktop/expense/Personal-Expense-Tracker-and-Budget-Dashboard/oracle/05_budget_check.sql) with `SET SERVEROUTPUT ON`:
   - Confirm the synthetic `'2099-01'` test block prints **`ALL 6 PL/SQL TEST CASES PASSED SUCCESSFULLY.`**
   - Confirm `2025-10` prints `Monthly Breach Count : 2` (`Shopping`, `Utilities`) and `Total Remaining Budget : INR -12,206.69`, and the 12-month loop inserts `108` rows with `23` total breaches.
   - Also run negative test: `EXEC CHECK_MONTHLY_BUDGET('2025-13');` (expect `ORA-20001`) and `EXEC CHECK_MONTHLY_BUDGET('2024-01');` (expect `ORA-20002`).

### B. Streamlit Dashboard Visual Check (Optional Browser Inspection)
1. Launch locally with `streamlit run dashboard/app.py` and open `http://localhost:8501`.
2. Verify all 6 KPI cards (`Total Expenses: ₹953,782.04`, `Total Refunds: ₹31,108.36`, `Net Spending: ₹922,673.68`, `Total Budget: ₹900,000.00`, `Budget Breaches: 23`), test sidebar filters (`2025-10` → `Net Spending: ₹95,827.44`, `Budget Breaches: 2`), test category drill-down + CSV export, and save screenshots to `reports/`.
