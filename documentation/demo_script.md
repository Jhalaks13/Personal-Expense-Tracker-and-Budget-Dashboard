# 3–5 Minute Internship Presentation & Demo Script

**Target Duration:** ~4 minutes (`~580 words` at a steady conversational pace)  
**Audience:** Technical Recruiter, Hiring Manager, or Senior Data Analyst  
**Visual Aids to Show:** `README.md` architecture diagram → `data/processed/` audit CSVs → Oracle SQL / PL/SQL scripts → Live Streamlit Dashboard (`streamlit run dashboard/app.py`)

---

### [0:00 – 0:45] 1. Introduction & The Business Problem
> "Hi, I'm excited to walk you through my **Personal Expense Tracker and Budget Dashboard**—an end-to-end data analytics project built using **Python, Oracle SQL, PL/SQL, and Streamlit + Plotly**.
>
> The problem I wanted to solve is one everyone faces with raw bank and UPI exports: they are messy. Raw transaction logs often have duplicate entries from overlapping exports, unclear merchant names, missing payment modes, month-end date boundary issues, and—most importantly—refunds mixed right next to regular purchases. If you just sum the `amount` column in Excel, refunds inflate your expenses instead of reducing them, and you can't reliably track monthly budgets."

---

### [0:45 – 1:30] 2. Solution Architecture & Dataset
> "To solve this cleanly, I designed a four-layer pipeline:
> 1. **Python (`pandas`)** cleans raw CSVs and classifies expenses.
> 2. **Oracle SQL** stores transactions, categories, and monthly budgets in normalized relational tables.
> 3. **PL/SQL** runs monthly budget validation and flags overspending.
> 4. **Streamlit and Plotly** power the interactive web dashboard for KPI tracking, filtering, and category-level drill-down.
>
> For testing, I generated a reproducible synthetic dataset for **FY 2025** (`2025-01-01` to `2025-12-31`) in Indian Rupees using realistic merchants like Swiggy, Zomato, Amazon India, Uber, IRCTC, and Tata Power. I intentionally preserved **1,000 raw transactions** with real-world edge cases: **15 duplicates**, **40 refunds**, **50 uncategorised transactions**, **18 missing text values**, and transactions on the **1st and last day** of all 12 months—alongside **108 monthly category budgets** (`12 months × 9 categories`)."

---

### [1:30 – 2:15] 3. Python Cleaning, Categorisation & Testing
> "In Python, my raw files are strictly read-only. `data_cleaning.py` detects and removes both **8 exact duplicates** and **7 content-identical duplicates** with differing IDs, logging all 15 to `duplicate_report.csv`—leaving **985 clean transactions**. It standardises dates to `YYYY-MM-DD`, validates positive numeric amounts, isolates any invalid rows rather than silently dropping them, and preserves refunds with positive amounts distinguished by `transaction_type = 'Refund'`.
>
> For categorisation, I intentionally avoided black-box ML and built transparent **word-boundary keyword rules** in `expense_categorization.py`. During testing, I actually caught a real substring bug where `'jio'` matched `'Ajio'` and `'cab'` matched `'cables'`—switching to regex word boundaries fixed all 41 mismatches down to zero. I also wrote **15 automated unit and app tests** covering edge cases like refund-greater-than-expense, empty zero-spending months, and Streamlit dashboard rendering, which helped me catch and fix a pandas empty-DataFrame `KeyError`."

---

### [2:15 – 3:05] 4. Oracle SQL & PL/SQL Budget Monitoring
> "Next, in Oracle SQL, I designed three normalized tables—`CATEGORIES`, `MONTHLY_BUDGETS`, and `EXPENSES`—enforced by primary keys, foreign keys, `UNIQUE`, and `CHECK` constraints, plus staging tables for easy CSV import in SQL Developer and four analytical views (`VW_MONTHLY_EXPENSE_SUMMARY`, `VW_CATEGORY_SPENDING`, `VW_BUDGET_VS_ACTUAL`, and `VW_EXPENSES_DETAIL`).
>
> On top of that, I wrote a PL/SQL stored procedure, `CHECK_MONTHLY_BUDGET`, that accepts any `YYYY-MM` month, validates input format, deletes old status rows so reruns never create duplicates, computes `Actual Spending = Gross Expenses - Refunds` using `NVL` to handle zero-transaction categories safely, and writes `'WITHIN BUDGET'` or `'BUDGET EXCEEDED'` into `BUDGET_STATUS`."

---

### [3:05 – 4:00] 5. Streamlit & Plotly Dashboard & Verified Findings
*(Show the live Streamlit dashboard at `http://localhost:8501`)*
> "For the interactive reporting layer, I built a responsive **Streamlit and Plotly** dashboard (`dashboard/app.py`) backed by modular, unit-tested calculation helpers in `dashboard_utils.py`. Users can slice by Month, Category, Payment Method, and Transaction Type, inspect 6 KPI cards and 5 interactive Plotly charts, drill down into top merchants per category, and export filtered transactions.
>
> From the reconciled FY 2025 data, four key findings stand out:
> - Total **Gross Expenses** were **₹9,53,782.04**, minus **₹31,108.36** in **Refunds**, giving **₹9,22,673.68** in **Net Spending**.
> - **Rent (24.1%)** and **Shopping (21.7%)** were the top categories, and **UPI** was the dominant payment channel with **545 transactions** (**₹5,25,470.13** net).
> - Spending peaked in **November (₹1,11,817.83)** and **October (₹95,827.44)** due to festive shopping.
> - Out of **108 budgeted category-months**, **23 breached budget**—**Utilities** breached most often (**7 months**), while **Shopping** had the largest single-month overspend (**₹31,866.07** over budget in November)."

---

### [4:00 – 4:30] 6. Conclusion & Honest Reflection
> "Overall, this project demonstrates how Python, SQL, PL/SQL, and Streamlit + Plotly work together with consistent business rules and reconciliation from raw data to an interactive web dashboard. Everything in Python and Streamlit is tested and running locally, and my next step is running the Oracle SQL and PL/SQL scripts in a live Oracle instance and automating the `oracledb` loader. Thank you—I'd be happy to answer any questions!"
