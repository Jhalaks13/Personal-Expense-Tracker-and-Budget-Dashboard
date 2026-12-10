-- ============================================================================
-- File        : oracle/02_insert_data.sql
-- Project     : Personal Expense Tracker and Budget Dashboard
-- Purpose     : Seed CATEGORIES and load MONTHLY_BUDGETS + EXPENSES from
--               SQL Developer staging tables with proper category_id mapping.
--
-- HOW TO USE WITH ORACLE SQL DEVELOPER:
--   Step 1: Run oracle/01_create_tables.sql to create core & staging tables.
--   Step 2: In SQL Developer Connections panel -> expand Tables:
--           a) Right-click STG_EXPENSES -> Import Data...
--              Select: data/processed/cleaned_expenses.csv (Header checked)
--           b) Right-click STG_MONTHLY_BUDGETS -> Import Data...
--              Select: data/raw/monthly_budgets.csv (Header checked)
--   Step 3: Run this script (oracle/02_insert_data.sql) to populate
--           CATEGORIES, MONTHLY_BUDGETS, and EXPENSES safely.
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 1. Seed master CATEGORIES (idempotent MERGE avoids duplicate errors)
-- ----------------------------------------------------------------------------
MERGE INTO CATEGORIES tgt
USING (
    SELECT 'Food'          AS category_name FROM DUAL UNION ALL
    SELECT 'Shopping'      AS category_name FROM DUAL UNION ALL
    SELECT 'Rent'          AS category_name FROM DUAL UNION ALL
    SELECT 'Travel'        AS category_name FROM DUAL UNION ALL
    SELECT 'Healthcare'    AS category_name FROM DUAL UNION ALL
    SELECT 'Education'     AS category_name FROM DUAL UNION ALL
    SELECT 'Entertainment' AS category_name FROM DUAL UNION ALL
    SELECT 'Utilities'     AS category_name FROM DUAL UNION ALL
    SELECT 'Others'        AS category_name FROM DUAL UNION ALL
    SELECT 'Uncategorised' AS category_name FROM DUAL
) src
ON (LOWER(tgt.category_name) = LOWER(src.category_name))
WHEN NOT MATCHED THEN
    INSERT (category_name)
    VALUES (src.category_name);

-- ----------------------------------------------------------------------------
-- 2. Load MONTHLY_BUDGETS from STG_MONTHLY_BUDGETS (mapping category -> category_id)
-- ----------------------------------------------------------------------------
MERGE INTO MONTHLY_BUDGETS tgt
USING (
    SELECT
        TRIM(s.month)         AS budget_month,
        c.category_id         AS category_id,
        ROUND(s.budget_amount, 2) AS budget_amount
    FROM STG_MONTHLY_BUDGETS s
    INNER JOIN CATEGORIES c
        ON LOWER(TRIM(s.category)) = LOWER(c.category_name)
) src
ON (tgt.budget_month = src.budget_month AND tgt.category_id = src.category_id)
WHEN MATCHED THEN
    UPDATE SET tgt.budget_amount = src.budget_amount
WHEN NOT MATCHED THEN
    INSERT (budget_month, category_id, budget_amount)
    VALUES (src.budget_month, src.category_id, src.budget_amount);

-- ----------------------------------------------------------------------------
-- 3. Load EXPENSES from STG_EXPENSES (mapping category -> category_id)
-- ----------------------------------------------------------------------------
MERGE INTO EXPENSES tgt
USING (
    SELECT
        TRIM(s.transaction_id)                         AS transaction_id,
        TO_DATE(TRIM(s.transaction_date), 'YYYY-MM-DD') AS transaction_date,
        NVL(TRIM(s.description), 'No Description')     AS description,
        ROUND(s.amount, 2)                             AS amount,
        TRIM(s.transaction_type)                       AS transaction_type,
        NVL(TRIM(s.payment_method), 'Unknown')         AS payment_method,
        c.category_id                                  AS category_id,
        NVL(TRIM(s.merchant), 'Unknown Merchant')      AS merchant
    FROM STG_EXPENSES s
    INNER JOIN CATEGORIES c
        ON LOWER(TRIM(s.category)) = LOWER(c.category_name)
) src
ON (tgt.transaction_id = src.transaction_id)
WHEN NOT MATCHED THEN
    INSERT (
        transaction_id,
        transaction_date,
        description,
        amount,
        transaction_type,
        payment_method,
        category_id,
        merchant
    )
    VALUES (
        src.transaction_id,
        src.transaction_date,
        src.description,
        src.amount,
        src.transaction_type,
        src.payment_method,
        src.category_id,
        src.merchant
    );

COMMIT;

-- ----------------------------------------------------------------------------
-- 4. Post-Load Verification Checks
-- ----------------------------------------------------------------------------
SELECT 'CATEGORIES' AS table_name, COUNT(*) AS row_count FROM CATEGORIES
UNION ALL
SELECT 'MONTHLY_BUDGETS', COUNT(*) FROM MONTHLY_BUDGETS
UNION ALL
SELECT 'EXPENSES', COUNT(*) FROM EXPENSES
UNION ALL
SELECT 'STG_EXPENSES (imported)', COUNT(*) FROM STG_EXPENSES
UNION ALL
SELECT 'STG_MONTHLY_BUDGETS (imported)', COUNT(*) FROM STG_MONTHLY_BUDGETS;

-- Check if any staging rows failed to map to a category_id (expected: 0 rows)
SELECT s.transaction_id, s.category AS unmapped_expense_category
FROM STG_EXPENSES s
LEFT JOIN CATEGORIES c
    ON LOWER(TRIM(s.category)) = LOWER(c.category_name)
WHERE c.category_id IS NULL;

SELECT s.month, s.category AS unmapped_budget_category
FROM STG_MONTHLY_BUDGETS s
LEFT JOIN CATEGORIES c
    ON LOWER(TRIM(s.category)) = LOWER(c.category_name)
WHERE c.category_id IS NULL;
