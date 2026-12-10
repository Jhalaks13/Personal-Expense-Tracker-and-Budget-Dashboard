"""
Tests for Streamlit Dashboard calculation helpers and app rendering.

Verifies that dashboard KPIs, filters, refund subtraction, and breach detection
stay 100% consistent with python/data_cleaning.py and oracle/05_budget_check.sql,
and verifies that dashboard/app.py renders without runtime errors via AppTest.
"""

from pathlib import Path
import unittest

import pandas as pd
from streamlit.testing.v1 import AppTest

from dashboard.dashboard_utils import (
    build_category_summary,
    build_merchant_drilldown,
    build_monthly_trend,
    build_payment_method_summary,
    compute_kpis,
    filter_budgets,
    filter_expenses,
    format_inr,
    load_cleaned_expenses,
    load_monthly_budgets,
)


class TestDashboardUtils(unittest.TestCase):
    """Verify financial rules and dashboard aggregations."""

    @classmethod
    def setUpClass(cls):
        cls.expenses_df = load_cleaned_expenses()
        cls.budgets_df = load_monthly_budgets()

    def test_full_fy2025_kpis_reconcile_with_pipeline(self):
        kpis = compute_kpis(self.expenses_df, self.budgets_df)
        self.assertEqual(kpis["transaction_count"], 985)
        self.assertEqual(kpis["expense_count"], 945)
        self.assertEqual(kpis["refund_count"], 40)
        self.assertEqual(kpis["total_expenses"], 953782.04)
        self.assertEqual(kpis["total_refunds"], 31108.36)
        self.assertEqual(kpis["net_spending"], 922673.68)
        self.assertEqual(kpis["total_budget"], 900000.00)
        self.assertEqual(kpis["remaining_budget"], -22673.68)
        self.assertEqual(kpis["remaining_budget_budgeted_only"], 47547.92)
        self.assertEqual(kpis["budget_breaches"], 23)

    def test_october_2025_filter_matches_expected_breaches(self):
        f_exp = filter_expenses(self.expenses_df, months=["2025-10"])
        f_bud = filter_budgets(self.budgets_df, months=["2025-10"])
        kpis = compute_kpis(f_exp, f_bud)
        self.assertEqual(kpis["total_expenses"], 98769.66)
        self.assertEqual(kpis["total_refunds"], 2942.22)
        self.assertEqual(kpis["net_spending"], 95827.44)
        self.assertEqual(kpis["total_budget"], 77500.00)
        self.assertEqual(kpis["remaining_budget"], -18327.44)
        self.assertEqual(kpis["remaining_budget_budgeted_only"], -12206.69)
        self.assertEqual(kpis["budget_breaches"], 2)

    def test_refund_only_filter_never_counts_refunds_as_positive_expenses(self):
        refund_only = filter_expenses(self.expenses_df, transaction_types=["Refund"])
        kpis = compute_kpis(refund_only, self.budgets_df)
        self.assertEqual(kpis["total_expenses"], 0.00)
        self.assertEqual(kpis["total_refunds"], 31108.36)
        self.assertEqual(kpis["net_spending"], -31108.36)
        self.assertEqual(kpis["budget_breaches"], 0)

    def test_edge_cases_refund_greater_than_expense_and_exact_budget(self):
        exp_df = pd.DataFrame(
            [
                {
                    "transaction_id": "T1",
                    "transaction_date": "2025-07-01",
                    "month": "2025-07",
                    "description": "Order",
                    "amount": 300.0,
                    "transaction_type": "Expense",
                    "payment_method": "UPI",
                    "category": "Shopping",
                    "merchant": "Amazon India",
                    "signed_amount": 300.0,
                },
                {
                    "transaction_id": "T2",
                    "transaction_date": "2025-07-02",
                    "month": "2025-07",
                    "description": "Return",
                    "amount": 800.0,
                    "transaction_type": "Refund",
                    "payment_method": "UPI",
                    "category": "Shopping",
                    "merchant": "Amazon India",
                    "signed_amount": -800.0,
                },
                {
                    "transaction_id": "T3",
                    "transaction_date": "2025-07-05",
                    "month": "2025-07",
                    "description": "Exact limit",
                    "amount": 5000.0,
                    "transaction_type": "Expense",
                    "payment_method": "UPI",
                    "category": "Travel",
                    "merchant": "IRCTC",
                    "signed_amount": 5000.0,
                },
            ]
        )
        bud_df = pd.DataFrame(
            [
                {"month": "2025-07", "category": "Shopping", "budget_amount": 1000.0},
                {"month": "2025-07", "category": "Travel", "budget_amount": 5000.0},
            ]
        )
        kpis = compute_kpis(exp_df, bud_df)
        self.assertEqual(kpis["total_expenses"], 5300.0)
        self.assertEqual(kpis["total_refunds"], 800.0)
        self.assertEqual(kpis["net_spending"], 4500.0)
        self.assertEqual(kpis["total_budget"], 6000.0)
        self.assertEqual(kpis["remaining_budget"], 1500.0)
        self.assertEqual(kpis["budget_breaches"], 0)

    def test_aggregations_and_drilldown_helpers(self):
        monthly = build_monthly_trend(self.expenses_df, self.budgets_df)
        cats = build_category_summary(self.expenses_df, self.budgets_df)
        pms = build_payment_method_summary(self.expenses_df)
        txns, merch = build_merchant_drilldown(self.expenses_df, "Food")

        self.assertEqual(len(monthly), 12)
        self.assertEqual(len(cats), 10)
        self.assertEqual(len(pms), 5)
        self.assertEqual(len(txns), 359)
        self.assertGreater(len(merch), 0)
        self.assertEqual(format_inr(-22673.68), "-₹22,673.68")
        self.assertEqual(format_inr(922673.68), "₹922,673.68")

    def test_streamlit_app_renders_without_errors(self):
        app_path = Path(__file__).resolve().parent.parent / "dashboard" / "app.py"
        at = AppTest.from_file(str(app_path), default_timeout=20)
        at.run()
        self.assertEqual(len(at.exception), 0, msg=f"Streamlit exceptions: {at.exception}")
        self.assertEqual(len(at.error), 0, msg=f"Streamlit errors: {at.error}")
        self.assertTrue(any("Personal Expense Tracker" in t.value for t in at.title))


if __name__ == "__main__":
    unittest.main()
