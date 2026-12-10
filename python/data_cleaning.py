"""
Data Cleaning & Validation Pipeline for Personal Expense Tracker.

Loads data/raw/expenses.csv (without ever modifying raw files), performs
validation, standardisation, duplicate detection, keyword-based expense
categorisation, and monthly reconciliation, and writes four processed outputs
to data/processed/:
1. cleaned_expenses.csv
2. duplicate_report.csv
3. data_quality_report.csv
4. monthly_expense_summary.csv
"""

from pathlib import Path
from typing import Dict, List, Tuple

import pandas as pd

try:
    from python.expense_categorization import categorize_expenses
except ImportError:
    from expense_categorization import categorize_expenses

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_EXPENSES_PATH = BASE_DIR / "data" / "raw" / "expenses.csv"
PROCESSED_DIR = BASE_DIR / "data" / "processed"

VALID_PAYMENT_METHODS = {
    "upi": "UPI",
    "cash": "Cash",
    "debit card": "Debit Card",
    "credit card": "Credit Card",
}

TRANSACTION_TYPE_MAP = {
    "expense": "Expense",
    "debit": "Expense",
    "dr": "Expense",
    "refund": "Refund",
    "credit": "Refund",
    "cr": "Refund",
}

CONTENT_KEY_COLS = [
    "transaction_date",
    "description",
    "amount",
    "transaction_type",
    "payment_method",
    "category",
    "merchant",
]


def load_raw_expenses(path: Path = RAW_EXPENSES_PATH) -> pd.DataFrame:
    """Load the raw expenses CSV while preserving empty strings as blanks."""
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def _parse_single_date(value: str):
    """
    Parse a date string into YYYY-MM-DD format.

    Supports ISO YYYY-MM-DD first, then common day-first formats (DD/MM/YYYY,
    DD-MM-YYYY). Returns None if parsing fails.
    """
    text = str(value).strip()
    if not text:
        return None

    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
        parsed = pd.to_datetime(text, format=fmt, errors="coerce")
        if pd.notna(parsed):
            return parsed.strftime("%Y-%m-%d")

    parsed = pd.to_datetime(text, errors="coerce")
    if pd.notna(parsed):
        return parsed.strftime("%Y-%m-%d")
    return None


def _parse_amount(value: object):
    """Convert raw amount text (optionally with currency symbols/commas) to float."""
    text = str(value).strip()
    if not text:
        return None
    cleaned = text.replace("₹", "").replace("INR", "").replace(",", "").strip()
    num = pd.to_numeric(cleaned, errors="coerce")
    if pd.isna(num):
        return None
    return round(float(num), 2)


def clean_and_validate_dataframe(
    raw_df: pd.DataFrame,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, List[Dict]]:
    """
    Clean, validate, deduplicate, and categorise an expenses DataFrame.

    Returns:
        cleaned_df: Final cleaned & categorised transactions
        duplicate_df: Removed exact and content-duplicate rows
        invalid_df: Isolated invalid records (never silently dropped)
        quality_report_df: Audit table of all cleaning operations & counts
        cleaning_log: List of audit dictionaries
    """
    df = raw_df.copy()
    cleaning_log: List[Dict] = []

    def add_log(check_name: str, category: str, count: int, action: str, details: str) -> None:
        cleaning_log.append(
            {
                "check_name": check_name,
                "category": category,
                "affected_count": int(count),
                "action_taken": action,
                "details": details,
            }
        )

    # 1. Trim whitespace across all columns
    for col in df.columns:
        df[col] = df[col].fillna("").astype(str).str.strip()

    # Audit raw missing values before filling/isolating
    raw_missing_summary = {
        col: int((df[col] == "").sum())
        for col in df.columns
    }
    add_log(
        "raw_missing_values_scan",
        "Audit",
        sum(raw_missing_summary.values()),
        "Scanned raw columns for blanks/nulls",
        str(raw_missing_summary),
    )

    # 2. Identify and remove duplicate records BEFORE filling text defaults
    # so raw duplicate matching is exact and transparent.
    exact_mask = df.duplicated(keep="first")
    exact_dups = df[exact_mask].copy()
    if not exact_dups.empty:
        exact_dups["duplicate_type"] = "Exact Duplicate"
        exact_dups["kept_transaction_id"] = exact_dups["transaction_id"]

    dedup_step1 = df[~exact_mask].copy().reset_index(drop=True)

    # Content duplicates: identical business fields even if transaction_id differs
    content_mask = dedup_step1.duplicated(subset=CONTENT_KEY_COLS, keep="first")
    content_dups = dedup_step1[content_mask].copy()
    if not content_dups.empty:
        content_dups["duplicate_type"] = "Content Duplicate"
        # Look up the first kept transaction_id for each content-duplicate group
        first_ids = dedup_step1[~content_mask].drop_duplicates(subset=CONTENT_KEY_COLS)
        id_lookup = first_ids.set_index(CONTENT_KEY_COLS)["transaction_id"].to_dict()
        content_dups["kept_transaction_id"] = [
            id_lookup.get(tuple(row[c] for c in CONTENT_KEY_COLS), "")
            for _, row in content_dups.iterrows()
        ]

    dedup_step2 = dedup_step1[~content_mask].copy().reset_index(drop=True)

    # Also guard against duplicate transaction_ids with differing content
    id_mask = dedup_step2.duplicated(subset=["transaction_id"], keep="first")
    id_dups = dedup_step2[id_mask].copy()
    if not id_dups.empty:
        id_dups["duplicate_type"] = "Duplicate Transaction ID"
        id_dups["kept_transaction_id"] = id_dups["transaction_id"]

    df_deduped = dedup_step2[~id_mask].copy().reset_index(drop=True)

    duplicate_frames = [d for d in (exact_dups, content_dups, id_dups) if not d.empty]
    if duplicate_frames:
        duplicate_df = pd.concat(duplicate_frames, ignore_index=True)
    else:
        duplicate_df = pd.DataFrame(
            columns=list(df.columns) + ["duplicate_type", "kept_transaction_id"]
        )

    add_log(
        "exact_duplicates_removed",
        "Deduplication",
        len(exact_dups),
        "Removed exact duplicate rows from cleaned output and logged to duplicate_report.csv",
        f"Exact full-row duplicates removed: {len(exact_dups)}",
    )
    add_log(
        "content_duplicates_removed",
        "Deduplication",
        len(content_dups),
        "Removed content-identical duplicate rows with different IDs and logged to duplicate_report.csv",
        f"Content-only duplicates removed: {len(content_dups)}",
    )

    # 3. Validate and standardise dates, amounts, and transaction types
    # Isolate invalid records instead of silently dropping them.
    parsed_dates = df_deduped["transaction_date"].apply(_parse_single_date)
    parsed_amounts = df_deduped["amount"].apply(_parse_amount)
    mapped_types = df_deduped["transaction_type"].str.lower().map(TRANSACTION_TYPE_MAP)

    invalid_reasons: List[str] = []
    for idx in range(len(df_deduped)):
        reasons = []
        if not df_deduped.loc[idx, "transaction_id"]:
            reasons.append("Missing transaction_id")
        if pd.isna(parsed_dates.iloc[idx]):
            reasons.append(f"Invalid date: '{df_deduped.loc[idx, 'transaction_date']}'")
        amt = parsed_amounts.iloc[idx]
        if pd.isna(amt):
            reasons.append(f"Non-numeric amount: '{df_deduped.loc[idx, 'amount']}'")
        elif float(amt) <= 0:
            reasons.append(f"Non-positive amount: {amt}")
        if pd.isna(mapped_types.iloc[idx]):
            reasons.append(f"Invalid transaction_type: '{df_deduped.loc[idx, 'transaction_type']}'")
        invalid_reasons.append("; ".join(reasons))

    df_deduped["transaction_date"] = parsed_dates
    df_deduped["amount"] = parsed_amounts
    df_deduped["transaction_type"] = mapped_types

    is_invalid = pd.Series(
        [bool(r) for r in invalid_reasons], index=df_deduped.index, dtype=bool
    )
    invalid_df = df_deduped[is_invalid].copy()
    if not invalid_df.empty:
        invalid_df["invalid_reason"] = [r for r in invalid_reasons if r]

    valid_df = df_deduped[~is_invalid].copy().reset_index(drop=True)

    invalid_details = (
        "; ".join(
            f"{row['transaction_id'] or '<NO_ID>'}: {row['invalid_reason']}"
            for _, row in invalid_df.iterrows()
        )
        if not invalid_df.empty
        else "None"
    )
    add_log(
        "invalid_records_isolated",
        "Validation",
        len(invalid_df),
        "Isolated invalid rows rather than silently discarding",
        invalid_details,
    )

    # 4. Standardise payment_method, missing description, and missing merchant
    missing_desc_count = int((valid_df["description"] == "").sum())
    valid_df.loc[valid_df["description"] == "", "description"] = "No Description"
    add_log(
        "missing_description_filled",
        "Imputation",
        missing_desc_count,
        "Filled blank descriptions with 'No Description'",
        f"Filled {missing_desc_count} missing description(s)",
    )

    missing_merchant_count = int((valid_df["merchant"] == "").sum())
    valid_df.loc[valid_df["merchant"] == "", "merchant"] = "Unknown Merchant"
    add_log(
        "missing_merchant_filled",
        "Imputation",
        missing_merchant_count,
        "Filled blank merchants with 'Unknown Merchant'",
        f"Filled {missing_merchant_count} missing merchant(s)",
    )

    raw_pm_lower = valid_df["payment_method"].str.lower()
    mapped_pm = raw_pm_lower.map(VALID_PAYMENT_METHODS)
    invalid_or_missing_pm_count = int(mapped_pm.isna().sum())
    valid_df["payment_method"] = mapped_pm.fillna("Unknown")
    add_log(
        "payment_method_standardised",
        "Standardisation",
        invalid_or_missing_pm_count,
        "Validated payment_method against allowed list; mapped missing/invalid to 'Unknown'",
        f"Mapped {invalid_or_missing_pm_count} missing/invalid payment_method value(s) to 'Unknown'",
    )

    # 5. Add canonical YYYY-MM month column and run keyword categorisation
    valid_df["month"] = valid_df["transaction_date"].str.slice(0, 7)
    valid_df = categorize_expenses(valid_df)

    # Ensure amount stays float rounded to 2 decimals and > 0
    valid_df["amount"] = valid_df["amount"].astype(float).round(2)

    refund_count = int((valid_df["transaction_type"] == "Refund").sum())
    uncat_count = int((valid_df["category"] == "Uncategorised").sum())
    add_log(
        "refunds_preserved",
        "Business Rule",
        refund_count,
        "Kept positive amounts with transaction_type='Refund' for net spend separation",
        f"Preserved {refund_count} refund transaction(s)",
    )
    add_log(
        "uncategorised_preserved",
        "Categorisation",
        uncat_count,
        "Assigned 'Uncategorised' when no keyword rule matched",
        f"Preserved {uncat_count} uncategorised transaction(s)",
    )

    # Sort cleanly by transaction_date and transaction_id
    output_cols = [
        "transaction_id",
        "transaction_date",
        "month",
        "description",
        "amount",
        "transaction_type",
        "payment_method",
        "category",
        "merchant",
    ]
    cleaned_df = valid_df[output_cols].sort_values(
        by=["transaction_date", "transaction_id"]
    ).reset_index(drop=True)

    quality_report_df = pd.DataFrame(cleaning_log)
    return cleaned_df, duplicate_df, invalid_df, quality_report_df, cleaning_log


def build_monthly_expense_summary(cleaned_df: pd.DataFrame) -> pd.DataFrame:
    """
    Build monthly reconciliation summary from cleaned transactions.

    Refunds are never added as positive expenses; instead:
    net_expense_amount = gross_expense_amount - refund_amount.
    """
    if cleaned_df.empty:
        return pd.DataFrame(
            columns=[
                "month",
                "total_transactions",
                "expense_count",
                "refund_count",
                "gross_expense_amount",
                "refund_amount",
                "net_expense_amount",
                "uncategorised_count",
                "uncategorised_amount",
            ]
        )

    rows = []
    for month, grp in cleaned_df.groupby("month", sort=True):
        expenses = grp[grp["transaction_type"] == "Expense"]
        refunds = grp[grp["transaction_type"] == "Refund"]
        uncat = expenses[expenses["category"] == "Uncategorised"]

        gross_exp = round(float(expenses["amount"].sum()), 2)
        refund_amt = round(float(refunds["amount"].sum()), 2)
        net_exp = round(gross_exp - refund_amt, 2)

        rows.append(
            {
                "month": month,
                "total_transactions": int(len(grp)),
                "expense_count": int(len(expenses)),
                "refund_count": int(len(refunds)),
                "gross_expense_amount": gross_exp,
                "refund_amount": refund_amt,
                "net_expense_amount": net_exp,
                "uncategorised_count": int(len(uncat)),
                "uncategorised_amount": round(float(uncat["amount"].sum()), 2),
            }
        )

    return pd.DataFrame(rows)


def run_cleaning_pipeline(
    raw_path: Path = RAW_EXPENSES_PATH,
    output_dir: Path = PROCESSED_DIR,
) -> Dict[str, object]:
    """Run the full cleaning pipeline and save all processed CSV reports."""
    raw_df = load_raw_expenses(raw_path)
    cleaned_df, duplicate_df, invalid_df, quality_report_df, _ = clean_and_validate_dataframe(raw_df)
    monthly_summary_df = build_monthly_expense_summary(cleaned_df)

    output_dir.mkdir(parents=True, exist_ok=True)
    cleaned_path = output_dir / "cleaned_expenses.csv"
    dup_path = output_dir / "duplicate_report.csv"
    quality_path = output_dir / "data_quality_report.csv"
    monthly_path = output_dir / "monthly_expense_summary.csv"

    cleaned_df.to_csv(cleaned_path, index=False, encoding="utf-8")
    duplicate_df.to_csv(dup_path, index=False, encoding="utf-8")
    quality_report_df.to_csv(quality_path, index=False, encoding="utf-8")
    monthly_summary_df.to_csv(monthly_path, index=False, encoding="utf-8")

    return {
        "raw_df": raw_df,
        "cleaned_df": cleaned_df,
        "duplicate_df": duplicate_df,
        "invalid_df": invalid_df,
        "quality_report_df": quality_report_df,
        "monthly_summary_df": monthly_summary_df,
        "paths": {
            "cleaned": cleaned_path,
            "duplicates": dup_path,
            "quality": quality_path,
            "monthly": monthly_path,
        },
    }


def print_comparison_report(result: Dict[str, object]) -> None:
    """Print raw vs cleaned comparison and monthly reconciliation summary."""
    raw_df: pd.DataFrame = result["raw_df"]
    cleaned_df: pd.DataFrame = result["cleaned_df"]
    duplicate_df: pd.DataFrame = result["duplicate_df"]
    invalid_df: pd.DataFrame = result["invalid_df"]
    monthly_df: pd.DataFrame = result["monthly_summary_df"]

    raw_refunds = raw_df[raw_df["transaction_type"] == "Refund"]
    raw_expenses = raw_df[raw_df["transaction_type"] == "Expense"]
    raw_uncat = raw_df[raw_df["category"] == "Uncategorised"]

    clean_refunds = cleaned_df[cleaned_df["transaction_type"] == "Refund"]
    clean_expenses = cleaned_df[cleaned_df["transaction_type"] == "Expense"]
    clean_uncat = cleaned_df[cleaned_df["category"] == "Uncategorised"]

    raw_exp_amt = pd.to_numeric(raw_expenses["amount"], errors="coerce").sum()
    raw_ref_amt = pd.to_numeric(raw_refunds["amount"], errors="coerce").sum()
    clean_exp_amt = clean_expenses["amount"].sum()
    clean_ref_amt = clean_refunds["amount"].sum()

    print("=== Raw vs Cleaned Data Comparison ===")
    print(f"Raw record count           : {len(raw_df)}")
    print(f"Cleaned record count       : {len(cleaned_df)}")
    print(f"Duplicates removed         : {len(duplicate_df)}")
    if not duplicate_df.empty:
        print(f"  Duplicate breakdown      : {duplicate_df['duplicate_type'].value_counts().to_dict()}")
    print(f"Invalid records isolated   : {len(invalid_df)}")
    print(f"Raw Expense count / total  : {len(raw_expenses)} / INR {raw_exp_amt:,.2f}")
    print(f"Clean Expense count / total: {len(clean_expenses)} / INR {clean_exp_amt:,.2f}")
    print(f"Raw Refund count / total   : {len(raw_refunds)} / INR {raw_ref_amt:,.2f}")
    print(f"Clean Refund count / total : {len(clean_refunds)} / INR {clean_ref_amt:,.2f}")
    print(f"Clean Net Expense total    : INR {clean_exp_amt - clean_ref_amt:,.2f}")
    print(f"Raw Uncategorised count    : {len(raw_uncat)}")
    print(f"Clean Uncategorised count  : {len(clean_uncat)}")
    print("\n=== Monthly Reconciliation Summary (Cleaned) ===")
    print(monthly_df.to_string(index=False))
    print("\nTotal across 12 months:")
    print(
        f"  Transactions={monthly_df['total_transactions'].sum()}, "
        f"Gross=INR {monthly_df['gross_expense_amount'].sum():,.2f}, "
        f"Refunds=INR {monthly_df['refund_amount'].sum():,.2f}, "
        f"Net=INR {monthly_df['net_expense_amount'].sum():,.2f}"
    )


if __name__ == "__main__":
    pipeline_result = run_cleaning_pipeline()
    print_comparison_report(pipeline_result)
