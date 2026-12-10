# KPI Definitions & Business Rules

All KPIs follow uniform calculation rules across **Python** (`data_cleaning.py`), **Oracle SQL** (`03_queries.sql`, `04_views.sql`), **PL/SQL** (`05_budget_check.sql`), and the **Streamlit Dashboard** (`dashboard/dashboard_utils.py`).

---

## 1. Core Financial Rules

1. **Positive Amount Storage:** Every transaction's `amount` is stored as a strictly positive decimal (`> 0`). The `transaction_type` column (`'Expense'` or `'Refund'`) determines whether it increases or decreases spending.
2. **Refund Separation:** Refunds must **never** be summed into gross expenses. They are tracked separately and subtracted when calculating net spending.
3. **Canonical Month Boundary:** Every transaction is assigned to `YYYY-MM` based on its standardised `transaction_date` (`YYYY-MM-DD`), ensuring month-start (`1st`) and month-end (`28th/30th/31st`) transactions stay aligned across all tools.

---

## 2. KPI Definitions

| KPI Name | Business Definition | Formula | FY 2025 Verified Benchmark |
| :--- | :--- | :--- | :---: |
| **Total Expenses** *(Gross)* | Total money spent on purchase transactions before refunds | `SUM(amount)` where `transaction_type = 'Expense'` | `INR 953,782.04` (`945` txns) |
| **Refund Amount** *(Total Refunds)* | Total money returned by merchants or cancelled bookings | `SUM(amount)` where `transaction_type = 'Refund'` | `INR 31,108.36` (`40` txns) |
| **Net Spending** | Actual out-of-pocket expenditure after subtracting refunds | `Total Expenses - Refund Amount` | `INR 922,673.68` |
| **Monthly Expenses** | Gross, refund, and net spending aggregated by `YYYY-MM` | `SUM` grouped by `budget_month` | `12` months (`2025-01`..`2025-12`) |
| **Category-wise Spending** | Net spending per category and its share of total net spending | `Category Net Spending / Total Net Spending` | `10` categories (incl. `Uncategorised`) |
| **Total Budget** | Sum of allocated monthly category limits | `SUM(budget_amount)` from `monthly_budgets` | `INR 900,000.00` (`108` pairs) |
| **Remaining Budget** | Unspent budget (negative indicates overspending) | `Total Budget - Net Spending` | `-INR 22,673.68` (all `10`) / `INR 47,547.92` (`9` budgeted) |
| **Budget Breach Count** | Number of budgeted `(Month, Category)` pairs where net spending exceeds limit | `COUNT(*)` where `Net Spending > Budget Amount` | `23` across 2025 (`2` in `2025-10`) |

---

## 3. Budget Status Classification Rules

- **PL/SQL (`BUDGET_STATUS.budget_status`):**
  - `BUDGET EXCEEDED`: `actual_spending > budget_amount`
  - `WITHIN BUDGET`: `actual_spending <= budget_amount` (includes exact equality `actual_spending = budget_amount`)
- **Oracle Analytical View (`VW_BUDGET_VS_ACTUAL.budget_status`):**
  - `BREACHED`: `net_actual_spent > budget_amount`
  - `WARNING`: `net_actual_spent >= 0.80 * budget_amount` and `<= budget_amount`
  - `OK`: `net_actual_spent < 0.80 * budget_amount`
