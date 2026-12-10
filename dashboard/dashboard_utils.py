"""
Dashboard Data Loading, Filtering, and KPI Helpers.

All financial metrics follow the exact same business rules as python/data_cleaning.py,
oracle/04_views.sql, and oracle/05_budget_check.sql:
- Total Expenses   = SUM(amount) where transaction_type == 'Expense'
- Total Refunds    = SUM(amount) where transaction_type == 'Refund'
- Net Spending     = Total Expenses - Total Refunds
- Remaining Budget = Total Budget - Net Spending
- Budget Breaches  = count of budgeted (month, category) pairs where
                     Net Spending > Budget Amount
"""

from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
CLEANED_EXPENSES_PATH = BASE_DIR / "data" / "processed" / "cleaned_expenses.csv"
MONTHLY_BUDGETS_PATH = BASE_DIR / "data" / "raw" / "monthly_budgets.csv"


def load_cleaned_expenses(path: Path = CLEANED_EXPENSES_PATH) -> pd.DataFrame:
    """Load cleaned transactions CSV with consistent types."""
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce").fillna(0.0).round(2)
    df["signed_amount"] = df.apply(
        lambda r: r["amount"] if r["transaction_type"] == "Expense" else -r["amount"],
        axis=1,
    )
    return df


def load_monthly_budgets(path: Path = MONTHLY_BUDGETS_PATH) -> pd.DataFrame:
    """Load monthly category-wise budget targets CSV."""
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    df["budget_amount"] = (
        pd.to_numeric(df["budget_amount"], errors="coerce").fillna(0.0).round(2)
    )
    return df


def format_inr(value: float) -> str:
    """Format a numeric INR value cleanly (e.g., ₹922,673.68 or -₹22,673.68)."""
    if value < 0:
        return f"-₹{abs(value):,.2f}"
    return f"₹{value:,.2f}"


def filter_expenses(
    expenses_df: pd.DataFrame,
    months: Optional[List[str]] = None,
    categories: Optional[List[str]] = None,
    payment_methods: Optional[List[str]] = None,
    transaction_types: Optional[List[str]] = None,
) -> pd.DataFrame:
    """Filter transactions by Month, Category, Payment Method, and Transaction Type."""
    filtered = expenses_df.copy()
    if months is not None:
        filtered = filtered[filtered["month"].isin(months)]
    if categories is not None:
        filtered = filtered[filtered["category"].isin(categories)]
    if payment_methods is not None:
        filtered = filtered[filtered["payment_method"].isin(payment_methods)]
    if transaction_types is not None:
        filtered = filtered[filtered["transaction_type"].isin(transaction_types)]
    return filtered.reset_index(drop=True)


def filter_budgets(
    budgets_df: pd.DataFrame,
    months: Optional[List[str]] = None,
    categories: Optional[List[str]] = None,
) -> pd.DataFrame:
    """Filter budgets by Month and Category (independent of payment/tx type)."""
    filtered = budgets_df.copy()
    if months is not None:
        filtered = filtered[filtered["month"].isin(months)]
    if categories is not None:
        filtered = filtered[filtered["category"].isin(categories)]
    return filtered.reset_index(drop=True)


def build_monthly_category_budget_status(
    filtered_expenses_df: pd.DataFrame,
    filtered_budgets_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Evaluate each budgeted (month, category) pair against net actual spending.

    Refunds reduce net actual spending and are never counted as positive expenses.
    """
    if filtered_budgets_df.empty:
        return pd.DataFrame(
            columns=[
                "month",
                "category",
                "budget_amount",
                "gross_expenses",
                "total_refunds",
                "net_spending",
                "remaining_budget",
                "breach_amount",
                "utilization_pct",
                "budget_status",
            ]
        )

    if filtered_expenses_df.empty:
        actuals = pd.DataFrame(
            columns=["month", "category", "gross_expenses", "total_refunds", "net_spending"]
        )
    else:
        exp = filtered_expenses_df
        actuals = (
            exp.groupby(["month", "category"], as_index=False)
            .apply(
                lambda g: pd.Series(
                    {
                        "gross_expenses": round(
                            float(g.loc[g["transaction_type"] == "Expense", "amount"].sum()), 2
                        ),
                        "total_refunds": round(
                            float(g.loc[g["transaction_type"] == "Refund", "amount"].sum()), 2
                        ),
                        "net_spending": round(float(g["signed_amount"].sum()), 2),
                    }
                ),
                include_groups=False,
            )
            .reset_index(drop=True)
        )

    merged = filtered_budgets_df.merge(actuals, on=["month", "category"], how="left").fillna(
        {"gross_expenses": 0.0, "total_refunds": 0.0, "net_spending": 0.0}
    )
    merged["remaining_budget"] = (merged["budget_amount"] - merged["net_spending"]).round(2)
    merged["breach_amount"] = merged.apply(
        lambda r: round(r["net_spending"] - r["budget_amount"], 2)
        if r["net_spending"] > r["budget_amount"]
        else 0.0,
        axis=1,
    )
    merged["utilization_pct"] = merged.apply(
        lambda r: round((r["net_spending"] / r["budget_amount"]) * 100.0, 2)
        if r["budget_amount"] > 0
        else 0.0,
        axis=1,
    )
    merged["budget_status"] = merged.apply(
        lambda r: "BUDGET EXCEEDED"
        if r["net_spending"] > r["budget_amount"]
        else ("WARNING" if r["net_spending"] >= r["budget_amount"] * 0.8 else "WITHIN BUDGET"),
        axis=1,
    )
    return merged.sort_values(by=["month", "category"]).reset_index(drop=True)


def compute_kpis(
    filtered_expenses_df: pd.DataFrame,
    filtered_budgets_df: pd.DataFrame,
) -> Dict[str, float]:
    """Compute all 6 core KPIs plus supporting counts from filtered datasets."""
    expenses_only = filtered_expenses_df[filtered_expenses_df["transaction_type"] == "Expense"]
    refunds_only = filtered_expenses_df[filtered_expenses_df["transaction_type"] == "Refund"]

    total_expenses = round(float(expenses_only["amount"].sum()), 2)
    total_refunds = round(float(refunds_only["amount"].sum()), 2)
    net_spending = round(total_expenses - total_refunds, 2)

    total_budget = round(float(filtered_budgets_df["budget_amount"].sum()), 2)
    remaining_budget = round(total_budget - net_spending, 2)

    budget_status_df = build_monthly_category_budget_status(
        filtered_expenses_df, filtered_budgets_df
    )
    budget_breaches = int((budget_status_df["budget_status"] == "BUDGET EXCEEDED").sum())

    budgeted_cats = set(filtered_budgets_df["category"].unique())
    budgeted_expenses = filtered_expenses_df[
        filtered_expenses_df["category"].isin(budgeted_cats)
    ]
    budgeted_net_spending = round(float(budgeted_expenses["signed_amount"].sum()), 2)
    remaining_budget_budgeted_only = round(total_budget - budgeted_net_spending, 2)

    uncat_rows = expenses_only[expenses_only["category"] == "Uncategorised"]

    return {
        "total_expenses": total_expenses,
        "total_refunds": total_refunds,
        "net_spending": net_spending,
        "total_budget": total_budget,
        "remaining_budget": remaining_budget,
        "remaining_budget_budgeted_only": remaining_budget_budgeted_only,
        "budget_breaches": budget_breaches,
        "budgeted_pairs_count": int(len(budget_status_df)),
        "transaction_count": int(len(filtered_expenses_df)),
        "expense_count": int(len(expenses_only)),
        "refund_count": int(len(refunds_only)),
        "uncategorised_count": int(len(uncat_rows)),
        "uncategorised_spending": round(float(uncat_rows["amount"].sum()), 2),
    }


def build_monthly_trend(
    filtered_expenses_df: pd.DataFrame,
    filtered_budgets_df: pd.DataFrame,
) -> pd.DataFrame:
    """Aggregate monthly Gross Expenses, Refunds, Net Spending, and Total Budget."""
    if filtered_expenses_df.empty:
        exp_m = pd.DataFrame(
            columns=[
                "month",
                "transaction_count",
                "gross_expenses",
                "total_refunds",
                "net_spending",
            ]
        )
    else:
        exp_m = (
            filtered_expenses_df.groupby("month", as_index=False)
            .apply(
                lambda g: pd.Series(
                    {
                        "transaction_count": int(len(g)),
                        "gross_expenses": round(
                            float(g.loc[g["transaction_type"] == "Expense", "amount"].sum()), 2
                        ),
                        "total_refunds": round(
                            float(g.loc[g["transaction_type"] == "Refund", "amount"].sum()), 2
                        ),
                        "net_spending": round(float(g["signed_amount"].sum()), 2),
                    }
                ),
                include_groups=False,
            )
            .reset_index(drop=True)
        )

    if filtered_budgets_df.empty:
        bud_m = pd.DataFrame(columns=["month", "total_budget"])
    else:
        bud_m = (
            filtered_budgets_df.groupby("month", as_index=False)["budget_amount"]
            .sum()
            .rename(columns={"budget_amount": "total_budget"})
        )
        bud_m["total_budget"] = bud_m["total_budget"].round(2)

    if exp_m.empty and bud_m.empty:
        return pd.DataFrame(
            columns=[
                "month",
                "transaction_count",
                "gross_expenses",
                "total_refunds",
                "net_spending",
                "total_budget",
            ]
        )

    merged = pd.merge(exp_m, bud_m, on="month", how="outer").fillna(
        {
            "transaction_count": 0,
            "gross_expenses": 0.0,
            "total_refunds": 0.0,
            "net_spending": 0.0,
            "total_budget": 0.0,
        }
    )
    merged["transaction_count"] = merged["transaction_count"].astype(int)
    return merged.sort_values("month").reset_index(drop=True)


def build_category_summary(
    filtered_expenses_df: pd.DataFrame,
    filtered_budgets_df: pd.DataFrame,
) -> pd.DataFrame:
    """Aggregate spending and budgets by Category."""
    if filtered_expenses_df.empty and filtered_budgets_df.empty:
        return pd.DataFrame(
            columns=[
                "category",
                "transaction_count",
                "gross_expenses",
                "total_refunds",
                "net_spending",
                "total_budget",
                "remaining_budget",
                "utilization_pct",
                "share_pct",
                "budget_status",
            ]
        )

    if filtered_expenses_df.empty:
        exp_c = pd.DataFrame(
            columns=[
                "category",
                "transaction_count",
                "gross_expenses",
                "total_refunds",
                "net_spending",
            ]
        )
    else:
        exp_c = (
            filtered_expenses_df.groupby("category", as_index=False)
            .apply(
                lambda g: pd.Series(
                    {
                        "transaction_count": int(len(g)),
                        "gross_expenses": round(
                            float(g.loc[g["transaction_type"] == "Expense", "amount"].sum()), 2
                        ),
                        "total_refunds": round(
                            float(g.loc[g["transaction_type"] == "Refund", "amount"].sum()), 2
                        ),
                        "net_spending": round(float(g["signed_amount"].sum()), 2),
                    }
                ),
                include_groups=False,
            )
            .reset_index(drop=True)
        )

    if filtered_budgets_df.empty:
        bud_c = pd.DataFrame(columns=["category", "total_budget"])
    else:
        bud_c = (
            filtered_budgets_df.groupby("category", as_index=False)["budget_amount"]
            .sum()
            .rename(columns={"budget_amount": "total_budget"})
        )
        bud_c["total_budget"] = bud_c["total_budget"].round(2)

    merged = pd.merge(exp_c, bud_c, on="category", how="outer").fillna(
        {
            "transaction_count": 0,
            "gross_expenses": 0.0,
            "total_refunds": 0.0,
            "net_spending": 0.0,
            "total_budget": 0.0,
        }
    )
    merged["transaction_count"] = merged["transaction_count"].astype(int)
    merged["remaining_budget"] = (merged["total_budget"] - merged["net_spending"]).round(2)
    merged["utilization_pct"] = merged.apply(
        lambda r: round((r["net_spending"] / r["total_budget"]) * 100.0, 2)
        if r["total_budget"] > 0
        else 0.0,
        axis=1,
    )
    total_positive_net = float(merged.loc[merged["net_spending"] > 0, "net_spending"].sum())
    merged["share_pct"] = merged["net_spending"].apply(
        lambda val: round((val / total_positive_net) * 100.0, 2)
        if total_positive_net > 0 and val > 0
        else 0.0
    )
    merged["budget_status"] = merged.apply(
        lambda r: "NO BUDGET"
        if r["total_budget"] <= 0
        else (
            "BUDGET EXCEEDED"
            if r["net_spending"] > r["total_budget"]
            else ("WARNING" if r["net_spending"] >= r["total_budget"] * 0.8 else "WITHIN BUDGET")
        ),
        axis=1,
    )
    return merged.sort_values("net_spending", ascending=False).reset_index(drop=True)


def build_payment_method_summary(filtered_expenses_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate transactions by Payment Method."""
    if filtered_expenses_df.empty:
        return pd.DataFrame(
            columns=[
                "payment_method",
                "transaction_count",
                "gross_expenses",
                "total_refunds",
                "net_spending",
                "share_pct",
            ]
        )

    pm_df = (
        filtered_expenses_df.groupby("payment_method", as_index=False)
        .apply(
            lambda g: pd.Series(
                {
                    "transaction_count": int(len(g)),
                    "gross_expenses": round(
                        float(g.loc[g["transaction_type"] == "Expense", "amount"].sum()), 2
                    ),
                    "total_refunds": round(
                        float(g.loc[g["transaction_type"] == "Refund", "amount"].sum()), 2
                    ),
                    "net_spending": round(float(g["signed_amount"].sum()), 2),
                }
            ),
            include_groups=False,
        )
        .reset_index(drop=True)
    )
    total_positive_net = float(pm_df.loc[pm_df["net_spending"] > 0, "net_spending"].sum())
    pm_df["share_pct"] = pm_df["net_spending"].apply(
        lambda val: round((val / total_positive_net) * 100.0, 2)
        if total_positive_net > 0 and val > 0
        else 0.0
    )
    return pm_df.sort_values("net_spending", ascending=False).reset_index(drop=True)


def build_merchant_drilldown(
    filtered_expenses_df: pd.DataFrame,
    selected_category: str,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Return (category_transactions, merchant_summary) for a selected category.
    """
    if selected_category == "All":
        cat_txns = filtered_expenses_df.copy()
    else:
        cat_txns = filtered_expenses_df[
            filtered_expenses_df["category"] == selected_category
        ].copy()

    if cat_txns.empty:
        return cat_txns, pd.DataFrame(
            columns=["merchant", "transaction_count", "gross_expenses", "total_refunds", "net_spending"]
        )

    merch_df = (
        cat_txns.groupby("merchant", as_index=False)
        .apply(
            lambda g: pd.Series(
                {
                    "transaction_count": int(len(g)),
                    "gross_expenses": round(
                        float(g.loc[g["transaction_type"] == "Expense", "amount"].sum()), 2
                    ),
                    "total_refunds": round(
                        float(g.loc[g["transaction_type"] == "Refund", "amount"].sum()), 2
                    ),
                    "net_spending": round(float(g["signed_amount"].sum()), 2),
                }
            ),
            include_groups=False,
        )
        .reset_index(drop=True)
        .sort_values("net_spending", ascending=False)
        .reset_index(drop=True)
    )
    return cat_txns.sort_values("transaction_date", ascending=False).reset_index(drop=True), merch_df
