-- ============================================================================
-- File        : oracle/04_views.sql
-- Project     : Personal Expense Tracker and Budget Dashboard
-- Purpose     : Create reusable reporting views for monthly expense summary,
--               category-wise spending, budget vs actual comparison, and
--               Power BI / analytics consumption.
-- Business Rule: Refunds are ALWAYS subtracted when calculating net spending.
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 1. VW_MONTHLY_EXPENSE_SUMMARY
--    Monthly gross expenses, refunds, net spending, and uncategorised totals
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW VW_MONTHLY_EXPENSE_SUMMARY AS
SELECT
    TO_CHAR(e.transaction_date, 'YYYY-MM') AS budget_month,
    COUNT(*) AS total_transactions,
    SUM(CASE WHEN e.transaction_type = 'Expense' THEN 1 ELSE 0 END) AS expense_count,
    SUM(CASE WHEN e.transaction_type = 'Refund'  THEN 1 ELSE 0 END) AS refund_count,
    ROUND(SUM(CASE WHEN e.transaction_type = 'Expense' THEN e.amount ELSE 0 END), 2) AS gross_expense_amount,
    ROUND(SUM(CASE WHEN e.transaction_type = 'Refund'  THEN e.amount ELSE 0 END), 2) AS refund_amount,
    ROUND(SUM(CASE WHEN e.transaction_type = 'Expense' THEN e.amount ELSE -e.amount END), 2) AS net_expense_amount,
    SUM(CASE WHEN c.category_name = 'Uncategorised' AND e.transaction_type = 'Expense' THEN 1 ELSE 0 END) AS uncategorised_count,
    ROUND(SUM(CASE WHEN c.category_name = 'Uncategorised' AND e.transaction_type = 'Expense' THEN e.amount ELSE 0 END), 2) AS uncategorised_amount
FROM EXPENSES e
INNER JOIN CATEGORIES c
    ON e.category_id = c.category_id
GROUP BY TO_CHAR(e.transaction_date, 'YYYY-MM');

-- ----------------------------------------------------------------------------
-- 2. VW_CATEGORY_SPENDING
--    Category-wise gross, refund, net spending, and percentage share
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW VW_CATEGORY_SPENDING AS
WITH cat_totals AS (
    SELECT
        c.category_id,
        c.category_name,
        COUNT(e.transaction_id) AS total_transactions,
        SUM(CASE WHEN e.transaction_type = 'Expense' THEN 1 ELSE 0 END) AS expense_count,
        SUM(CASE WHEN e.transaction_type = 'Refund'  THEN 1 ELSE 0 END) AS refund_count,
        ROUND(NVL(SUM(CASE WHEN e.transaction_type = 'Expense' THEN e.amount ELSE 0 END), 0), 2) AS gross_expense_amount,
        ROUND(NVL(SUM(CASE WHEN e.transaction_type = 'Refund'  THEN e.amount ELSE 0 END), 0), 2) AS refund_amount,
        ROUND(NVL(SUM(CASE WHEN e.transaction_type = 'Expense' THEN e.amount ELSE -e.amount END), 0), 2) AS net_expense_amount
    FROM CATEGORIES c
    LEFT JOIN EXPENSES e
        ON c.category_id = e.category_id
    GROUP BY c.category_id, c.category_name
)
SELECT
    category_id,
    category_name,
    total_transactions,
    expense_count,
    refund_count,
    gross_expense_amount,
    refund_amount,
    net_expense_amount,
    ROUND(
        net_expense_amount * 100 / NULLIF(SUM(net_expense_amount) OVER (), 0),
        2
    ) AS pct_share_of_net_spend
FROM cat_totals;

-- ----------------------------------------------------------------------------
-- 3. VW_BUDGET_VS_ACTUAL
--    Monthly category-wise budget targets vs net actual spending
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW VW_BUDGET_VS_ACTUAL AS
WITH monthly_cat_actuals AS (
    SELECT
        TO_CHAR(e.transaction_date, 'YYYY-MM') AS budget_month,
        e.category_id,
        ROUND(SUM(CASE WHEN e.transaction_type = 'Expense' THEN e.amount ELSE 0 END), 2) AS gross_expense_amount,
        ROUND(SUM(CASE WHEN e.transaction_type = 'Refund'  THEN e.amount ELSE 0 END), 2) AS refund_amount,
        ROUND(SUM(CASE WHEN e.transaction_type = 'Expense' THEN e.amount ELSE -e.amount END), 2) AS net_actual_spent
    FROM EXPENSES e
    GROUP BY TO_CHAR(e.transaction_date, 'YYYY-MM'), e.category_id
)
SELECT
    b.budget_id,
    b.budget_month,
    b.category_id,
    c.category_name,
    b.budget_amount,
    NVL(a.gross_expense_amount, 0) AS gross_expense_amount,
    NVL(a.refund_amount, 0)        AS refund_amount,
    NVL(a.net_actual_spent, 0)     AS net_actual_spent,
    ROUND(b.budget_amount - NVL(a.net_actual_spent, 0), 2) AS remaining_budget,
    ROUND(
        CASE
            WHEN NVL(a.net_actual_spent, 0) > b.budget_amount
            THEN NVL(a.net_actual_spent, 0) - b.budget_amount
            ELSE 0
        END,
        2
    ) AS breach_amount,
    ROUND(NVL(a.net_actual_spent, 0) * 100 / b.budget_amount, 2) AS utilization_pct,
    CASE
        WHEN NVL(a.net_actual_spent, 0) > b.budget_amount        THEN 'BREACHED'
        WHEN NVL(a.net_actual_spent, 0) >= b.budget_amount * 0.8 THEN 'WARNING'
        ELSE 'OK'
    END AS budget_status
FROM MONTHLY_BUDGETS b
INNER JOIN CATEGORIES c
    ON b.category_id = c.category_id
LEFT JOIN monthly_cat_actuals a
    ON b.budget_month = a.budget_month
   AND b.category_id  = a.category_id;

-- ----------------------------------------------------------------------------
-- 4. VW_EXPENSES_DETAIL
--    Denormalised transaction view for ad-hoc analysis and Power BI
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW VW_EXPENSES_DETAIL AS
SELECT
    e.transaction_id,
    e.transaction_date,
    TO_CHAR(e.transaction_date, 'YYYY-MM') AS budget_month,
    e.description,
    e.merchant,
    e.category_id,
    c.category_name,
    e.payment_method,
    e.transaction_type,
    e.amount,
    CASE
        WHEN e.transaction_type = 'Expense' THEN e.amount
        ELSE -e.amount
    END AS signed_amount
FROM EXPENSES e
INNER JOIN CATEGORIES c
    ON e.category_id = c.category_id;
