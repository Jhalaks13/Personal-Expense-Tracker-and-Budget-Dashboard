# Problem Statement & Project Objectives

## 1. Business Problem

Personal financial statements exported from banks, UPI apps, and cards are typically messy and fragmented. Raw transaction logs often contain:
- **Duplicate records** from overlapping statement exports or double-posted payments.
- **Unstructured merchant strings** and **uncategorised transactions** (e.g., P2P UPI or POS terminal codes) that make category-level budgeting difficult.
- **Refunds and reversals** mixed alongside purchases, which inflate total spending if summed naively.
- **Missing text fields** (blank merchant names, descriptions, or payment modes) and **inconsistent date formats**, especially around month-start and month-end settlement boundaries.

Without a structured data pipeline and automated budget monitoring, tracking monthly spending against category limits relies on error-prone manual spreadsheets.

---

## 2. Project Objectives

1. **Standardise & Clean Raw Financial Data (Python / pandas):**
   Build a reproducible pipeline that preserves raw files intact, isolates invalid records, removes exact and content duplicates into an audit log, standardises dates (`YYYY-MM-DD`) and positive numeric amounts, separates `Expense` and `Refund` rows, and reconciles 12-month totals.
2. **Automate Expense Categorisation (Python):**
   Apply transparent, word-boundary keyword rules on merchant names and descriptions to classify transactions into 9 spending categories (`Food`, `Shopping`, `Rent`, `Travel`, `Healthcare`, `Education`, `Entertainment`, `Utilities`, `Others`) while flagging unmatched items as `Uncategorised`.
3. **Design a Relational Database & Reporting Layer (Oracle SQL):**
   Store cleaned transactions, master categories, and monthly category-wise budgets in normalized Oracle tables (`CATEGORIES`, `MONTHLY_BUDGETS`, `EXPENSES`) enforced by primary keys, foreign keys, `UNIQUE`, and `CHECK` constraints, plus analytical views (`VW_*`).
4. **Automate Monthly Budget Validation & Breach Detection (PL/SQL):**
   Implement `CHECK_MONTHLY_BUDGET` to compute net actual spending (`Expenses - Refunds`), calculate remaining budgets, detect overspending (`BUDGET EXCEEDED`), and store idempotent monthly results in `BUDGET_STATUS`.
5. **Deliver an Interactive Web Analytics Dashboard (Streamlit & Plotly):**
   Build an interactive Python web dashboard (`dashboard/app.py`) reading the cleaned transactions and monthly budgets to surface executive KPIs, Plotly trend/distribution charts, Month/Category/Payment/Type filters, category-level drill-down, and searchable transaction exports.
