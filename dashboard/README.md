# Streamlit & Plotly Analytics Dashboard

This folder contains the interactive web dashboard for the **Personal Expense Tracker and Budget Dashboard**, built with **Python, Streamlit, and Plotly**.

---

## 1. Files in `dashboard/`

- **`app.py`**: Main Streamlit application featuring sidebar filters, 6 executive KPI cards, 5 Plotly visualizations, category-level merchant drill-down, budget breach table, and a searchable transaction explorer with CSV download.
- **`dashboard_utils.py`**: Pure data loading, filtering, KPI calculation, and aggregation helpers shared across the UI and automated unit tests (`tests/test_dashboard_utils.py`).

---

## 2. Dashboard Features

### Interactive Filters (Sidebar)
- **Month (`YYYY-MM`)**
- **Category** (`Food`, `Shopping`, `Rent`, `Travel`, `Healthcare`, `Education`, `Entertainment`, `Utilities`, `Others`, `Uncategorised`)
- **Payment Method** (`UPI`, `Debit Card`, `Credit Card`, `Cash`, `Unknown`)
- **Transaction Type** (`Expense`, `Refund`)

### Executive KPI Cards
1. **Total Expenses** (`SUM(amount)` where `transaction_type = 'Expense'`)
2. **Total Refunds** (`SUM(amount)` where `transaction_type = 'Refund'`)
3. **Net Spending** (`Total Expenses - Total Refunds`)
4. **Total Budget** (`SUM(budget_amount)` across selected months and categories)
5. **Remaining Budget** (`Total Budget - Net Spending`)
6. **Budget Breaches** (count of budgeted `(month, category)` pairs where `Net Spending > Budget Amount`)

### Interactive Plotly Visualizations
1. **Monthly Spending Trend vs Budget** — Line chart showing monthly net spending against allocated monthly budget.
2. **Category-wise Net Spending** — Donut chart showing percentage share across categories.
3. **Budget vs Actual Net Spending** — Grouped horizontal bar chart highlighting breached categories in crimson red.
4. **Payment Method Distribution** — Pie chart showing spending share by payment channel.
5. **Monthly Expense Comparison** — Grouped column chart comparing Gross Expenses, Total Refunds, and Net Spending.
6. **Category-Level Drill-Down & Transaction Explorer** — Category selector, Top Merchants chart, monthly breach status table, keyword search, and CSV export.

---

## 3. How to Run Locally

Run from the repository root (`Personal-Expense-Tracker-and-Budget-Dashboard/`):

```bash
# 1. Install dependencies (if not already installed)
pip install -r requirements.txt

# 2. Ensure processed data exists (optional if already generated)
python python/data_cleaning.py

# 3. Launch the Streamlit dashboard
streamlit run dashboard/app.py
```

The dashboard opens automatically in your browser at `http://localhost:8501`.
