# Data Dictionary

This dictionary documents every table and file across **CSV datasets**, **Oracle SQL**, and the **Streamlit Dashboard**.

---

## 1. Raw & Processed CSV Files

### A. `data/raw/expenses.csv` (`1,000` rows) & `data/processed/cleaned_expenses.csv` (`985` rows)
| Column | Data Type | Constraints / Allowed Values | Description |
| :--- | :--- | :--- | :--- |
| `transaction_id` | String (`VARCHAR2(30)`) | Unique PK in cleaned (`TXN2025xxxx`) | Unique transaction identifier |
| `transaction_date` | Date (`YYYY-MM-DD`) | `NOT NULL`, `2025-01-01` to `2025-12-31` | Date transaction occurred |
| `month` *(processed only)* | String (`YYYY-MM`) | `2025-01` to `2025-12` | Canonical budget month derived from `transaction_date` |
| `description` | String (`VARCHAR2(255)`) | Blank filled with `'No Description'` in cleaned | Raw or standardised narration text |
| `amount` | Decimal (`NUMBER(12,2)`) | Strictly `> 0` | Transaction value in Indian Rupees (INR) |
| `transaction_type` | String (`VARCHAR2(10)`) | `'Expense'` or `'Refund'` | Determines whether amount adds to or reduces net spend |
| `payment_method` | String (`VARCHAR2(30)`) | `'UPI'`, `'Debit Card'`, `'Credit Card'`, `'Cash'`, `'Unknown'` | Payment channel used |
| `category` | String (`VARCHAR2(50)`) | `9` core categories + `'Uncategorised'` | Keyword-matched spending category |
| `merchant` | String (`VARCHAR2(150)`) | Blank filled with `'Unknown Merchant'` in cleaned | Merchant or payee name |

### B. `data/raw/monthly_budgets.csv` (`108` rows)
| Column | Data Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `month` | String (`YYYY-MM`) | `2025-01` to `2025-12` | Target budget month |
| `category` | String (`VARCHAR2(50)`) | `9` budgeted categories | Budgeted expense category |
| `budget_amount` | Decimal (`NUMBER(12,2)`) | Strictly `> 0` | Monthly spending limit in INR |

### C. Supporting Python Audit Files (`data/processed/`)
- **`duplicate_report.csv`** (`15` rows): Removed duplicates with `duplicate_type` (`Exact Duplicate` / `Content Duplicate`) and `kept_transaction_id`.
- **`data_quality_report.csv`** (`9` rows): Audit log (`check_name`, `category`, `affected_count`, `action_taken`, `details`).
- **`monthly_expense_summary.csv`** (`12` rows): Monthly reconciliation (`month`, `total_transactions`, `expense_count`, `refund_count`, `gross_expense_amount`, `refund_amount`, `net_expense_amount`, `uncategorised_count`, `uncategorised_amount`).

---

## 2. Oracle Database Schema (`oracle/01_create_tables.sql`, `oracle/05_budget_check.sql`)

### `CATEGORIES`
| Column | Oracle Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `category_id` | `NUMBER` | Identity PK (`pk_categories`) | Surrogate key |
| `category_name` | `VARCHAR2(50)` | `NOT NULL`, `UNIQUE` (`uq_categories_name`) | Master category name (`10` rows) |

### `MONTHLY_BUDGETS`
| Column | Oracle Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `budget_id` | `NUMBER` | Identity PK (`pk_monthly_budgets`) | Surrogate key |
| `budget_month` | `VARCHAR2(7)` | `NOT NULL`, `CHECK (REGEXP_LIKE(..., '^[0-9]{4}-[0-9]{2}$'))` | Budget month (`YYYY-MM`) |
| `category_id` | `NUMBER` | `NOT NULL`, FK → `CATEGORIES(category_id)` | Category reference |
| `budget_amount` | `NUMBER(12,2)` | `NOT NULL`, `CHECK (budget_amount > 0)` | Monthly budget limit (INR) |
| *Table Constraint* | — | `UNIQUE (budget_month, category_id)` | One budget row per month per category |

### `EXPENSES`
| Column | Oracle Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `transaction_id` | `VARCHAR2(30)` | PK (`pk_expenses`) | Unique transaction ID |
| `transaction_date` | `DATE` | `NOT NULL` | Transaction date |
| `description` | `VARCHAR2(255)` | `NOT NULL` | Cleaned transaction description |
| `amount` | `NUMBER(12,2)` | `NOT NULL`, `CHECK (amount > 0)` | Positive INR amount |
| `transaction_type` | `VARCHAR2(10)` | `NOT NULL`, `CHECK IN ('Expense', 'Refund')` | Transaction direction |
| `payment_method` | `VARCHAR2(30)` | `NOT NULL` | Validated payment method |
| `category_id` | `NUMBER` | `NOT NULL`, FK → `CATEGORIES(category_id)` | Category reference |
| `merchant` | `VARCHAR2(150)` | `NOT NULL` | Cleaned merchant name |

### `BUDGET_STATUS` (PL/SQL Output Table)
| Column | Oracle Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `status_id` | `NUMBER` | Identity PK (`pk_budget_status`) | Surrogate key |
| `budget_month` | `VARCHAR2(7)` | `NOT NULL`, `YYYY-MM` format CHECK | Validated month |
| `category_id` | `NUMBER` | `NOT NULL`, FK → `CATEGORIES(category_id)` | Category reference |
| `budget_amount` | `NUMBER(12,2)` | `NOT NULL` | Allocated monthly budget |
| `actual_spending` | `NUMBER(12,2)` | `NOT NULL` | Net actual spend (`Expense - Refund`) |
| `remaining_budget` | `NUMBER(12,2)` | `NOT NULL` | `budget_amount - actual_spending` |
| `budget_status` | `VARCHAR2(20)` | `NOT NULL`, `CHECK IN ('WITHIN BUDGET', 'BUDGET EXCEEDED')` | Breach flag |
| `checked_on` | `DATE` | `DEFAULT SYSDATE NOT NULL` | Timestamp of last PL/SQL check |
| *Table Constraint* | — | `UNIQUE (budget_month, category_id)` | Prevents duplicate rerun rows |

---

## 3. Oracle Analytical Views (`oracle/04_views.sql`)
- **`VW_MONTHLY_EXPENSE_SUMMARY`**: Monthly transaction counts, gross expenses, refunds, net spending, and uncategorised totals.
- **`VW_CATEGORY_SPENDING`**: Category-wise gross, refund, net spending, and `% share of net spend`.
- **`VW_BUDGET_VS_ACTUAL`**: Monthly category-wise budget vs net actual spend, remaining budget, breach amount, utilization `%`, and status (`OK`, `WARNING`, `BREACHED`).
- **`VW_EXPENSES_DETAIL`**: Transaction-level view joining `EXPENSES` and `CATEGORIES` with `budget_month` and `signed_amount`.
