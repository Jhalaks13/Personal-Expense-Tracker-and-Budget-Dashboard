"""
Tests for Python data cleaning, keyword categorisation, and monthly reconciliation.

Covers:
1. Duplicate removal (exact and content duplicates)
2. Missing categories & uncategorised keyword fallback
3. Refunds handling (positive amount + Refund type + net expense subtraction)
4. Date conversion & invalid date isolation
5. Invalid amounts isolation & currency string parsing
6. Month-start / month-end boundary transactions
7. Monthly totals & raw-vs-cleaned reconciliation
"""

from pathlib import Path
import unittest

import pandas as pd

from python.data_cleaning import (
    RAW_EXPENSES_PATH,
    build_monthly_expense_summary,
    clean_and_validate_dataframe,
    load_raw_expenses,
)
from python.expense_categorization import categorize_transaction


class TestExpensePipeline(unittest.TestCase):
    """Unit and integration tests for data cleaning and categorisation."""

    def test_duplicate_removal_exact_and_content(self):
        raw_df = pd.DataFrame(
            [
                {
                    "transaction_id": "T1",
                    "transaction_date": "2025-03-10",
                    "description": "Swiggy lunch",
                    "amount": "250.00",
                    "transaction_type": "Expense",
                    "payment_method": "UPI",
                    "category": "Food",
                    "merchant": "Swiggy",
                },
                # Exact duplicate of T1
                {
                    "transaction_id": "T1",
                    "transaction_date": "2025-03-10",
                    "description": "Swiggy lunch",
                    "amount": "250.00",
                    "transaction_type": "Expense",
                    "payment_method": "UPI",
                    "category": "Food",
                    "merchant": "Swiggy",
                },
                # Content duplicate of T1 with different ID
                {
                    "transaction_id": "T2",
                    "transaction_date": "2025-03-10",
                    "description": "Swiggy lunch",
                    "amount": "250.00",
                    "transaction_type": "Expense",
                    "payment_method": "UPI",
                    "category": "Food",
                    "merchant": "Swiggy",
                },
            ]
        )

        cleaned_df, duplicate_df, invalid_df, _, _ = clean_and_validate_dataframe(raw_df)
        self.assertEqual(len(cleaned_df), 1)
        self.assertEqual(len(duplicate_df), 2)
        self.assertEqual(len(invalid_df), 0)
        self.assertEqual(
            set(duplicate_df["duplicate_type"]),
            {"Exact Duplicate", "Content Duplicate"},
        )

    def test_missing_categories_and_uncategorised_fallback(self):
        self.assertEqual(categorize_transaction("Ajio casual wear", "Ajio"), "Shopping")
        self.assertEqual(categorize_transaction("Prime Video rental", "Amazon Prime"), "Entertainment")
        self.assertEqual(categorize_transaction("Amazon textbook purchase", "Amazon Books"), "Education")
        self.assertEqual(categorize_transaction("Reliance Digital cables", "Reliance Digital"), "Shopping")
        self.assertEqual(categorize_transaction("UPI/P2P/TRANSFER/991", "Unknown Merchant"), "Uncategorised")
        self.assertEqual(categorize_transaction("", ""), "Uncategorised")

        raw_df = pd.DataFrame(
            [
                {
                    "transaction_id": "T10",
                    "transaction_date": "2025-05-12",
                    "description": "Zomato dinner order",
                    "amount": "450",
                    "transaction_type": "Expense",
                    "payment_method": "",
                    "category": "",
                    "merchant": "",
                },
                {
                    "transaction_id": "T11",
                    "transaction_date": "2025-05-13",
                    "description": "QR PAY MERCHANT 3182",
                    "amount": "190",
                    "transaction_type": "Expense",
                    "payment_method": "Cash",
                    "category": "",
                    "merchant": "",
                },
            ]
        )
        cleaned_df, _, _, _, _ = clean_and_validate_dataframe(raw_df)
        self.assertEqual(cleaned_df.loc[0, "category"], "Food")
        self.assertEqual(cleaned_df.loc[0, "merchant"], "Unknown Merchant")
        self.assertEqual(cleaned_df.loc[0, "payment_method"], "Unknown")
        self.assertEqual(cleaned_df.loc[1, "category"], "Uncategorised")

    def test_refunds_preserved_and_subtracted_from_net(self):
        raw_df = pd.DataFrame(
            [
                {
                    "transaction_id": "T20",
                    "transaction_date": "2025-06-05",
                    "description": "Amazon India online order",
                    "amount": "1500.00",
                    "transaction_type": "Expense",
                    "payment_method": "Credit Card",
                    "category": "",
                    "merchant": "Amazon India",
                },
                {
                    "transaction_id": "T21",
                    "transaction_date": "2025-06-08",
                    "description": "Refund - Amazon India returned item",
                    "amount": "500.00",
                    "transaction_type": "credit",
                    "payment_method": "Credit Card",
                    "category": "",
                    "merchant": "Amazon India",
                },
            ]
        )
        cleaned_df, _, _, _, _ = clean_and_validate_dataframe(raw_df)
        self.assertEqual(list(cleaned_df["transaction_type"]), ["Expense", "Refund"])
        self.assertTrue((cleaned_df["amount"] > 0).all())

        monthly_df = build_monthly_expense_summary(cleaned_df)
        self.assertEqual(monthly_df.loc[0, "gross_expense_amount"], 1500.00)
        self.assertEqual(monthly_df.loc[0, "refund_amount"], 500.00)
        self.assertEqual(monthly_df.loc[0, "net_expense_amount"], 1000.00)

    def test_date_conversion_and_invalid_dates(self):
        raw_df = pd.DataFrame(
            [
                {
                    "transaction_id": "T30",
                    "transaction_date": "31/01/2025",
                    "description": "Swiggy order",
                    "amount": "200",
                    "transaction_type": "Expense",
                    "payment_method": "UPI",
                    "category": "Food",
                    "merchant": "Swiggy",
                },
                {
                    "transaction_id": "T31",
                    "transaction_date": "invalid-date",
                    "description": "Swiggy order",
                    "amount": "200",
                    "transaction_type": "Expense",
                    "payment_method": "UPI",
                    "category": "Food",
                    "merchant": "Swiggy",
                },
            ]
        )
        cleaned_df, _, invalid_df, _, _ = clean_and_validate_dataframe(raw_df)
        self.assertEqual(len(cleaned_df), 1)
        self.assertEqual(cleaned_df.loc[0, "transaction_date"], "2025-01-31")
        self.assertEqual(cleaned_df.loc[0, "month"], "2025-01")
        self.assertEqual(len(invalid_df), 1)
        self.assertEqual(invalid_df.iloc[0]["transaction_id"], "T31")

    def test_invalid_amounts_isolated_and_currency_parsed(self):
        raw_df = pd.DataFrame(
            [
                {
                    "transaction_id": "T40",
                    "transaction_date": "2025-04-10",
                    "description": "Uber cab",
                    "amount": "₹1,250.50",
                    "transaction_type": "Expense",
                    "payment_method": "UPI",
                    "category": "Travel",
                    "merchant": "Uber India",
                },
                {
                    "transaction_id": "T41",
                    "transaction_date": "2025-04-10",
                    "description": "Bad text amount",
                    "amount": "not_a_number",
                    "transaction_type": "Expense",
                    "payment_method": "UPI",
                    "category": "Travel",
                    "merchant": "Uber India",
                },
                {
                    "transaction_id": "T42",
                    "transaction_date": "2025-04-10",
                    "description": "Negative amount",
                    "amount": "-100",
                    "transaction_type": "Expense",
                    "payment_method": "UPI",
                    "category": "Travel",
                    "merchant": "Uber India",
                },
                {
                    "transaction_id": "T43",
                    "transaction_date": "2025-04-10",
                    "description": "Zero amount",
                    "amount": "0",
                    "transaction_type": "Expense",
                    "payment_method": "UPI",
                    "category": "Travel",
                    "merchant": "Uber India",
                },
            ]
        )
        cleaned_df, _, invalid_df, _, _ = clean_and_validate_dataframe(raw_df)
        self.assertEqual(len(cleaned_df), 1)
        self.assertEqual(cleaned_df.loc[0, "amount"], 1250.50)
        self.assertEqual(len(invalid_df), 3)
        self.assertEqual(set(invalid_df["transaction_id"]), {"T41", "T42", "T43"})

    def test_month_end_boundary_transactions(self):
        raw_df = pd.DataFrame(
            [
                {
                    "transaction_id": "T50",
                    "transaction_date": "2025-02-28",
                    "description": "Tata Power electricity bill",
                    "amount": "1800",
                    "transaction_type": "Expense",
                    "payment_method": "UPI",
                    "category": "Utilities",
                    "merchant": "Tata Power",
                },
                {
                    "transaction_id": "T51",
                    "transaction_date": "2025-03-01",
                    "description": "Monthly house rent transfer",
                    "amount": "18500",
                    "transaction_type": "Expense",
                    "payment_method": "UPI",
                    "category": "Rent",
                    "merchant": "NoBroker Pay",
                },
            ]
        )
        cleaned_df, _, _, _, _ = clean_and_validate_dataframe(raw_df)
        monthly_df = build_monthly_expense_summary(cleaned_df)
        self.assertEqual(list(monthly_df["month"]), ["2025-02", "2025-03"])
        self.assertEqual(list(monthly_df["net_expense_amount"]), [1800.0, 18500.0])

    def test_full_dataset_reconciliation(self):
        raw_df = load_raw_expenses(RAW_EXPENSES_PATH)
        cleaned_df, duplicate_df, invalid_df, _, _ = clean_and_validate_dataframe(raw_df)
        monthly_df = build_monthly_expense_summary(cleaned_df)

        self.assertEqual(len(raw_df), 1000)
        self.assertEqual(len(duplicate_df), 15)
        self.assertEqual(len(invalid_df), 0)
        self.assertEqual(len(cleaned_df), 985)
        self.assertEqual(len(monthly_df), 12)

        # Monthly totals must reconcile exactly with cleaned transactions
        gross_cleaned = round(
            float(cleaned_df.loc[cleaned_df["transaction_type"] == "Expense", "amount"].sum()), 2
        )
        refund_cleaned = round(
            float(cleaned_df.loc[cleaned_df["transaction_type"] == "Refund", "amount"].sum()), 2
        )
        self.assertEqual(round(float(monthly_df["gross_expense_amount"].sum()), 2), gross_cleaned)
        self.assertEqual(round(float(monthly_df["refund_amount"].sum()), 2), refund_cleaned)
        self.assertEqual(
            round(float(monthly_df["net_expense_amount"].sum()), 2),
            round(gross_cleaned - refund_cleaned, 2),
        )
        self.assertEqual(int((cleaned_df["category"] == "Uncategorised").sum()), 50)
        self.assertEqual(int((cleaned_df["transaction_type"] == "Refund").sum()), 40)

    def test_refund_greater_than_expenses_in_category(self):
        raw_df = pd.DataFrame(
            [
                {
                    "transaction_id": "T60",
                    "transaction_date": "2025-07-02",
                    "description": "Amazon India order",
                    "amount": "300.00",
                    "transaction_type": "Expense",
                    "payment_method": "UPI",
                    "category": "Shopping",
                    "merchant": "Amazon India",
                },
                {
                    "transaction_id": "T61",
                    "transaction_date": "2025-07-05",
                    "description": "Refund - Amazon India return",
                    "amount": "800.00",
                    "transaction_type": "Refund",
                    "payment_method": "UPI",
                    "category": "Shopping",
                    "merchant": "Amazon India",
                },
            ]
        )
        cleaned_df, _, invalid_df, _, _ = clean_and_validate_dataframe(raw_df)
        self.assertEqual(len(invalid_df), 0)
        self.assertTrue((cleaned_df["amount"] > 0).all())
        monthly_df = build_monthly_expense_summary(cleaned_df)
        self.assertEqual(monthly_df.loc[0, "gross_expense_amount"], 300.00)
        self.assertEqual(monthly_df.loc[0, "refund_amount"], 800.00)
        self.assertEqual(monthly_df.loc[0, "net_expense_amount"], -500.00)

    def test_zero_spending_month_and_empty_dataframe(self):
        empty_raw = pd.DataFrame(
            columns=[
                "transaction_id",
                "transaction_date",
                "description",
                "amount",
                "transaction_type",
                "payment_method",
                "category",
                "merchant",
            ]
        )
        cleaned_df, dup_df, invalid_df, _, _ = clean_and_validate_dataframe(empty_raw)
        monthly_df = build_monthly_expense_summary(cleaned_df)
        self.assertEqual(len(cleaned_df), 0)
        self.assertEqual(len(dup_df), 0)
        self.assertEqual(len(invalid_df), 0)
        self.assertEqual(len(monthly_df), 0)


if __name__ == "__main__":
    unittest.main()
