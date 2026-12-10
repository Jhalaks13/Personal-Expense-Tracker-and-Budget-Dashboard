-- ============================================================================
-- File        : oracle/03_queries.sql
-- Project     : Personal Expense Tracker and Budget Dashboard
-- Purpose     : Business analytics queries (KPIs, trends, budget vs actual)
--               and post-load data validation & reconciliation checks.
-- Prerequisites: Run 01_create_tables.sql, 02_insert_data.sql, and 04_views.sql
-- ============================================================================

-- ============================================================================
-- PART A: CORE ANALYTICAL QUERIES
-- ============================================================================

-- 1. Total Expenses, Total Refunds, and Net Spending After Refunds
SELECT
    COUNT(*) AS total_transactions,
    SUM(CASE WHEN transaction_type = 'Expense' THEN 1 ELSE 0 END) AS expense_count,
    SUM(CASE WHEN transaction_type = 'Refund'  THEN 1 ELSE 0 END) AS refund_count,
    ROUND(SUM(CASE WHEN transaction_type = 'Expense' THEN amount ELSE 0 END), 2) AS total_gross_expenses,
    ROUND(SUM(CASE WHEN transaction_type = 'Refund'  THEN amount ELSE 0 END), 2) AS total_refund_amount,
    ROUND(SUM(CASE WHEN transaction_type = 'Expense' THEN amount ELSE -amount END), 2) AS net_spending_after_refunds
FROM EXPENSES;

-- 2. Monthly Expenses (Gross, Refunds, and Net Spending)
SELECT
    budget_month,
    total_transactions,
    expense_count,
    refund_count,
    gross_expense_amount,
    refund_amount,
    net_expense_amount,
    uncategorised_count
FROM VW_MONTHLY_EXPENSE_SUMMARY
ORDER BY budget_month;

-- 3. Category-Wise Expenses (Ordered by Highest Net Spending)
SELECT
    category_name,
    total_transactions,
    expense_count,
    refund_count,
    gross_expense_amount,
    refund_amount,
    net_expense_amount,
    pct_share_of_net_spend
FROM VW_CATEGORY_SPENDING
ORDER BY net_expense_amount DESC;

-- 4. Payment-Method-Wise Expenses
SELECT
    payment_method,
    COUNT(*) AS total_transactions,
    SUM(CASE WHEN transaction_type = 'Expense' THEN 1 ELSE 0 END) AS expense_count,
    SUM(CASE WHEN transaction_type = 'Refund'  THEN 1 ELSE 0 END) AS refund_count,
    ROUND(SUM(CASE WHEN transaction_type = 'Expense' THEN amount ELSE 0 END), 2) AS gross_expense_amount,
    ROUND(SUM(CASE WHEN transaction_type = 'Refund'  THEN amount ELSE 0 END), 2) AS refund_amount,
    ROUND(SUM(CASE WHEN transaction_type = 'Expense' THEN amount ELSE -amount END), 2) AS net_expense_amount
FROM EXPENSES
GROUP BY payment_method
ORDER BY net_expense_amount DESC;

-- 5. Refunds Analysis (By Category & By Month)
-- 5a. Refunds by Category
SELECT
    c.category_name,
    COUNT(*) AS refund_count,
    ROUND(SUM(e.amount), 2) AS total_refund_amount,
    ROUND(AVG(e.amount), 2) AS avg_refund_amount
FROM EXPENSES e
INNER JOIN CATEGORIES c
    ON e.category_id = c.category_id
WHERE e.transaction_type = 'Refund'
GROUP BY c.category_name
ORDER BY total_refund_amount DESC;

-- 5b. Refunds by Month
SELECT
    TO_CHAR(transaction_date, 'YYYY-MM') AS budget_month,
    COUNT(*) AS refund_count,
    ROUND(SUM(amount), 2) AS total_refund_amount
FROM EXPENSES
WHERE transaction_type = 'Refund'
GROUP BY TO_CHAR(transaction_date, 'YYYY-MM')
ORDER BY budget_month;

-- 6. Net Spending After Refunds (Category x Month Summary)
SELECT
    TO_CHAR(e.transaction_date, 'YYYY-MM') AS budget_month,
    c.category_name,
    ROUND(SUM(CASE WHEN e.transaction_type = 'Expense' THEN e.amount ELSE 0 END), 2) AS gross_spent,
    ROUND(SUM(CASE WHEN e.transaction_type = 'Refund'  THEN e.amount ELSE 0 END), 2) AS refund_amount,
    ROUND(SUM(CASE WHEN e.transaction_type = 'Expense' THEN e.amount ELSE -e.amount END), 2) AS net_spent
FROM EXPENSES e
INNER JOIN CATEGORIES c
    ON e.category_id = c.category_id
GROUP BY TO_CHAR(e.transaction_date, 'YYYY-MM'), c.category_name
ORDER BY budget_month, net_spent DESC;

-- 7. Budget Versus Actual Spending
-- 7a. Overall Budget Status Summary (Count of Breached / Warning / OK)
SELECT
    budget_status,
    COUNT(*) AS category_month_count,
    ROUND(SUM(budget_amount), 2) AS total_budgeted,
    ROUND(SUM(net_actual_spent), 2) AS total_net_spent,
    ROUND(SUM(breach_amount), 2) AS total_breach_amount
FROM VW_BUDGET_VS_ACTUAL
GROUP BY budget_status
ORDER BY category_month_count DESC;

-- 7b. Detailed Breached Category-Months (Highest Overspend First)
SELECT
    budget_month,
    category_name,
    budget_amount,
    gross_expense_amount,
    refund_amount,
    net_actual_spent,
    remaining_budget,
    breach_amount,
    utilization_pct
FROM VW_BUDGET_VS_ACTUAL
WHERE budget_status = 'BREACHED'
ORDER BY breach_amount DESC, budget_month;

-- 8. Monthly Spending Trends (Month-over-Month Change using LAG)
SELECT
    budget_month,
    net_expense_amount,
    LAG(net_expense_amount) OVER (ORDER BY budget_month) AS prev_month_net,
    ROUND(
        net_expense_amount - LAG(net_expense_amount) OVER (ORDER BY budget_month),
        2
    ) AS mom_change_inr,
    ROUND(
        (net_expense_amount - LAG(net_expense_amount) OVER (ORDER BY budget_month)) * 100
        / NULLIF(LAG(net_expense_amount) OVER (ORDER BY budget_month), 0),
        2
    ) AS mom_change_pct
FROM VW_MONTHLY_EXPENSE_SUMMARY
ORDER BY budget_month;


-- ============================================================================
-- PART B: DATA VALIDATION & PYTHON RECONCILIATION CHECKS
-- ============================================================================

-- V1. Check for duplicate transaction_id values (expected: 0 rows)
SELECT transaction_id, COUNT(*) AS duplicate_count
FROM EXPENSES
GROUP BY transaction_id
HAVING COUNT(*) > 1;

-- V2. Check foreign key integrity: orphan category_id in EXPENSES (expected: 0 rows)
SELECT e.transaction_id, e.category_id
FROM EXPENSES e
LEFT JOIN CATEGORIES c
    ON e.category_id = c.category_id
WHERE c.category_id IS NULL;

-- V3. Check foreign key integrity: orphan category_id in MONTHLY_BUDGETS (expected: 0 rows)
SELECT b.budget_id, b.budget_month, b.category_id
FROM MONTHLY_BUDGETS b
LEFT JOIN CATEGORIES c
    ON b.category_id = c.category_id
WHERE c.category_id IS NULL;

-- V4. Check duplicate (budget_month, category_id) pairs in MONTHLY_BUDGETS (expected: 0 rows)
SELECT budget_month, category_id, COUNT(*) AS duplicate_count
FROM MONTHLY_BUDGETS
GROUP BY budget_month, category_id
HAVING COUNT(*) > 1;

-- V5. Verify 12-month budget coverage (expected: 12 months, 9 categories each = 108 rows)
SELECT
    COUNT(*) AS total_budget_rows,
    COUNT(DISTINCT budget_month) AS distinct_months,
    COUNT(DISTINCT category_id) AS distinct_budgeted_categories
FROM MONTHLY_BUDGETS;

-- V6. Verify date range, positive amounts, and refund calculation consistency
-- Expected against Python cleaned_expenses.csv:
--   total_rows = 985, gross = 953782.04, refunds = 31108.36, net = 922673.68
SELECT
    COUNT(*) AS total_rows,
    TO_CHAR(MIN(transaction_date), 'YYYY-MM-DD') AS min_date,
    TO_CHAR(MAX(transaction_date), 'YYYY-MM-DD') AS max_date,
    SUM(CASE WHEN amount <= 0 THEN 1 ELSE 0 END) AS non_positive_amount_count,
    ROUND(SUM(CASE WHEN transaction_type = 'Expense' THEN amount ELSE 0 END), 2) AS gross_total,
    ROUND(SUM(CASE WHEN transaction_type = 'Refund'  THEN amount ELSE 0 END), 2) AS refund_total,
    ROUND(SUM(CASE WHEN transaction_type = 'Expense' THEN amount ELSE -amount END), 2) AS net_total,
    ROUND(
        SUM(CASE WHEN transaction_type = 'Expense' THEN amount ELSE 0 END)
        - SUM(CASE WHEN transaction_type = 'Refund' THEN amount ELSE 0 END)
        - SUM(CASE WHEN transaction_type = 'Expense' THEN amount ELSE -amount END),
        2
    ) AS refund_reconciliation_diff
FROM EXPENSES;

-- V7. Monthly reconciliation table (compare row-by-row with data/processed/monthly_expense_summary.csv)
SELECT
    budget_month,
    total_transactions,
    expense_count,
    refund_count,
    gross_expense_amount,
    refund_amount,
    net_expense_amount,
    uncategorised_count,
    uncategorised_amount
FROM VW_MONTHLY_EXPENSE_SUMMARY
ORDER BY budget_month;
