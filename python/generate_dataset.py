"""
Synthetic Dataset Generator for Personal Expense Tracker & Budget Dashboard.

Generates two raw CSV files in data/raw/:
1. expenses.csv         (~1,000 synthetic Indian Rupee transactions for 2025)
2. monthly_budgets.csv  (12-month category-wise budget targets for 2025)

All data-quality edge cases (refunds, uncategorised transactions, duplicates,
missing text values, and month-start/month-end boundary dates) are preserved
intentionally in the raw files for downstream cleaning and validation.
"""

from calendar import monthrange
from datetime import date, timedelta
from pathlib import Path
import random

import pandas as pd

# Fixed seed for full reproducibility
RANDOM_SEED = 42

# Project paths
BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DATA_DIR = BASE_DIR / "data" / "raw"
EXPENSES_PATH = RAW_DATA_DIR / "expenses.csv"
BUDGETS_PATH = RAW_DATA_DIR / "monthly_budgets.csv"

# Categories and realistic monthly budget limits (INR)
MONTHLY_BUDGET_BASE = {
    "Rent": 19000.00,
    "Food": 12000.00,
    "Shopping": 15000.00,
    "Travel": 9000.00,
    "Utilities": 6000.00,
    "Entertainment": 3500.00,
    "Healthcare": 3500.00,
    "Education": 3500.00,
    "Others": 3000.00,
}

PAYMENT_METHODS = ["UPI", "Debit Card", "Credit Card", "Cash"]
PAYMENT_WEIGHTS = [0.55, 0.18, 0.20, 0.07]

# Realistic Indian merchants, descriptions, and typical INR spend ranges
CATEGORY_TEMPLATES = {
    "Food": {
        "range": (80, 620),
        "merchants": [
            ("Swiggy", ["Swiggy food order", "Swiggy Instamart groceries", "Swiggy lunch delivery"]),
            ("Zomato", ["Zomato dinner order", "Zomato snacks delivery", "Zomato Gold dining"]),
            ("Blinkit", ["Blinkit quick groceries", "Blinkit daily essentials"]),
            ("BigBasket", ["BigBasket weekly groceries", "BigBasket fruits and vegetables"]),
            ("Chai Point", ["Chai Point tea and snacks", "Chai Point evening order"]),
            ("Haldiram's", ["Haldiram's family meal", "Haldiram's sweets and snacks"]),
            ("DMart", ["DMart monthly groceries", "DMart household food items"]),
        ],
    },
    "Shopping": {
        "range": (250, 1750),
        "merchants": [
            ("Amazon India", ["Amazon India online order", "Amazon home essentials", "Amazon electronics accessory"]),
            ("Flipkart", ["Flipkart fashion order", "Flipkart mobile accessory", "Flipkart kitchenware"]),
            ("Myntra", ["Myntra clothing purchase", "Myntra footwear order"]),
            ("Ajio", ["Ajio apparel shopping", "Ajio casual wear"]),
            ("Reliance Digital", ["Reliance Digital gadget purchase", "Reliance Digital cables"]),
            ("Nykaa", ["Nykaa personal care order", "Nykaa grooming kit"]),
            ("Decathlon India", ["Decathlon sports gear", "Decathlon fitness apparel"]),
        ],
    },
    "Travel": {
        "range": (60, 1300),
        "merchants": [
            ("Uber India", ["Uber auto ride", "Uber cab commute", "Uber airport drop"]),
            ("Ola Cabs", ["Ola office cab", "Ola city ride"]),
            ("Rapido", ["Rapido bike taxi", "Rapido short commute"]),
            ("Delhi Metro", ["Metro smart card recharge", "Metro daily travel"]),
            ("IRCTC", ["IRCTC train ticket booking", "IRCTC Tatkal reservation"]),
            ("IndiGo Airlines", ["IndiGo domestic flight booking", "IndiGo web check-in baggage"]),
            ("IndianOil", ["IndianOil petrol refill", "IndianOil highway fuel"]),
        ],
    },
    "Utilities": {
        "range": (299, 1650),
        "merchants": [
            ("Airtel", ["Airtel postpaid mobile bill", "Airtel prepaid recharge"]),
            ("Jio Fiber", ["JioFiber broadband monthly plan", "Jio mobile recharge"]),
            ("Tata Power", ["Tata Power electricity bill", "Monthly power bill payment"]),
            ("BESCOM", ["BESCOM electricity bill", "Home power bill UPI"]),
            ("Indane Gas", ["Indane LPG cylinder refill", "Indane gas booking"]),
            ("ACT Fibernet", ["ACT Fibernet internet bill", "Home Wi-Fi renewal"]),
        ],
    },
    "Entertainment": {
        "range": (149, 1050),
        "merchants": [
            ("BookMyShow", ["BookMyShow movie tickets", "BookMyShow weekend show"]),
            ("PVR Cinemas", ["PVR movie and popcorn", "PVR IMAX ticket"]),
            ("Netflix India", ["Netflix monthly subscription", "Netflix streaming plan"]),
            ("Spotify India", ["Spotify Premium monthly", "Spotify music plan"]),
            ("Amazon Prime", ["Amazon Prime subscription", "Prime Video rental"]),
            ("INOX Movies", ["INOX weekend cinema", "INOX movie booking"]),
        ],
    },
    "Healthcare": {
        "range": (150, 1450),
        "merchants": [
            ("Apollo Pharmacy", ["Apollo Pharmacy medicines", "Apollo wellness purchase"]),
            ("Tata 1mg", ["Tata 1mg medicine order", "1mg health checkup"]),
            ("PharmEasy", ["PharmEasy prescription refill", "PharmEasy lab test"]),
            ("Practo", ["Practo doctor consultation", "Practo clinic booking"]),
            ("Dr Lal PathLabs", ["Dr Lal PathLabs blood test", "Diagnostic lab screening"]),
        ],
    },
    "Education": {
        "range": (399, 1950),
        "merchants": [
            ("Udemy", ["Udemy Python SQL course", "Udemy Power BI bootcamp"]),
            ("Coursera", ["Coursera monthly certificate", "Coursera data analytics track"]),
            ("Crossword", ["Crossword technical books", "Crossword study material"]),
            ("Amazon Books", ["Amazon textbook purchase", "Exam prep workbook"]),
            ("Unacademy", ["Unacademy test series", "Online workshop fee"]),
        ],
    },
    "Others": {
        "range": (120, 1400),
        "merchants": [
            ("Urban Company", ["Urban Company home cleaning", "Urban Company AC service"]),
            ("BlueDart", ["BlueDart courier parcel", "Document courier charges"]),
            ("India Post", ["India Post speed post", "Registered parcel fee"]),
            ("Society Maintenance", ["Apartment maintenance fee", "Parking charges"]),
            ("Local Service", ["Laundry and ironing bill", "Key maker and repairs"]),
        ],
    },
}

REFUND_TEMPLATES = [
    ("Shopping", "Amazon India", "Refund - Amazon India returned item", (350, 2800), "Credit Card"),
    ("Shopping", "Flipkart", "Refund - Flipkart order cancellation", (400, 2400), "UPI"),
    ("Shopping", "Myntra", "Refund - Myntra size exchange return", (600, 2200), "Debit Card"),
    ("Food", "Swiggy", "Refund - Swiggy missing item adjustment", (110, 550), "UPI"),
    ("Food", "Zomato", "Refund - Zomato cancelled restaurant order", (150, 650), "UPI"),
    ("Travel", "IRCTC", "Refund - IRCTC train ticket cancellation", (380, 1900), "Credit Card"),
    ("Travel", "Uber India", "Refund - Uber fare adjustment credit", (80, 350), "UPI"),
    ("Entertainment", "BookMyShow", "Refund - BookMyShow event cancelled", (250, 1100), "Debit Card"),
    ("Healthcare", "Tata 1mg", "Refund - Tata 1mg out-of-stock medicine", (220, 950), "UPI"),
]

UNCATEGORISED_TEMPLATES = [
    ("Unknown Merchant", "UPI/P2P/TRANSFER/REF88412"),
    ("Local Store", "POS PURCHASE LOCAL MART 4412"),
    ("QR Merchant", "QR PAY MERCHANT 3182"),
    ("ATM Cash", "ATM CASH WDL CHG 0412"),
    ("IMPS Transfer", "IMPS/REF/771230/PAYMENT"),
    ("Misc Vendor", "MISC CARD SWIPE TXN 9012"),
]


def random_date_in_month(rng: random.Random, year: int, month: int) -> date:
    """Return a random date within the given year and month."""
    last_day = monthrange(year, month)[1]
    day = rng.randint(1, last_day)
    return date(year, month, day)


def build_monthly_budgets() -> pd.DataFrame:
    """Create 12-month category-wise budget targets for 2025."""
    rows = []
    for month in range(1, 13):
        month_str = f"2025-{month:02d}"
        for category, base_amount in MONTHLY_BUDGET_BASE.items():
            budget_amt = base_amount
            # Slight realistic seasonal budget bump for festive Shopping in Oct-Nov
            if category == "Shopping" and month in (10, 11):
                budget_amt = 18000.00
            rows.append(
                {
                    "month": month_str,
                    "category": category,
                    "budget_amount": round(budget_amt, 2),
                }
            )
    return pd.DataFrame(rows)


def generate_expenses(rng: random.Random) -> pd.DataFrame:
    """Generate ~1,000 raw synthetic transactions for 2025 with realistic edge cases."""
    base_records = []

    def add_record(
        tx_date: date,
        description: str,
        amount: float,
        tx_type: str,
        payment_method: str,
        category: str,
        merchant: str,
    ) -> None:
        base_records.append(
            {
                "transaction_date": tx_date.strftime("%Y-%m-%d"),
                "description": description,
                "amount": round(float(amount), 2),
                "transaction_type": tx_type,
                "payment_method": payment_method,
                "category": category,
                "merchant": merchant,
            }
        )

    # 1. Guaranteed month-start (Rent) & month-end (Utilities/Food) transactions across all 12 months
    for month in range(1, 13):
        first_day = date(2025, month, 1)
        last_day = date(2025, month, monthrange(2025, month)[1])

        # Month-start Rent on the 1st of every month
        add_record(
            tx_date=first_day,
            description="Monthly house rent transfer",
            amount=18500.00,
            tx_type="Expense",
            payment_method="UPI" if month % 2 == 1 else "Debit Card",
            category="Rent",
            merchant="NoBroker Pay",
        )

        # Month-end Utilities or Food transaction on the exact last day of every month
        add_record(
            tx_date=last_day,
            description="Month-end electricity and utility settlement",
            amount=rng.uniform(1400, 2900),
            tx_type="Expense",
            payment_method="UPI",
            category="Utilities",
            merchant="Tata Power",
        )

    # 2. Regular monthly expenses across categories (aiming for ~890 transactions)
    # Weights reflect realistic personal expense frequency in India
    category_monthly_counts = {
        "Food": 32,
        "Shopping": 13,
        "Travel": 12,
        "Utilities": 4,
        "Entertainment": 5,
        "Healthcare": 3,
        "Education": 2,
        "Others": 3,
    }

    for month in range(1, 13):
        for category, base_count in category_monthly_counts.items():
            # Seasonal spikes so certain months breach budgets realistically
            count = base_count + rng.randint(-2, 2)
            if category == "Shopping" and month in (10, 11):  # Diwali festive shopping
                count += 6
            if category == "Travel" and month in (5, 12):      # Summer / year-end trips
                count += 4
            if category == "Healthcare" and month in (7, 8):   # Monsoon clinic/pharmacy visits
                count += 3

            low, high = CATEGORY_TEMPLATES[category]["range"]
            merchants = CATEGORY_TEMPLATES[category]["merchants"]

            for _ in range(max(1, count)):
                merchant, desc_options = rng.choice(merchants)
                description = rng.choice(desc_options)
                amount = rng.uniform(low, high)
                # Occasional higher-ticket Shopping/Travel purchase
                if category == "Shopping" and month in (10, 11) and rng.random() < 0.25:
                    amount = rng.uniform(3500, 7500)
                if category == "Travel" and month in (5, 12) and rng.random() < 0.25:
                    amount = rng.uniform(3200, 6200)

                payment_method = rng.choices(PAYMENT_METHODS, weights=PAYMENT_WEIGHTS, k=1)[0]
                tx_date = random_date_in_month(rng, 2025, month)
                add_record(
                    tx_date=tx_date,
                    description=description,
                    amount=amount,
                    tx_type="Expense",
                    payment_method=payment_method,
                    category=category,
                    merchant=merchant,
                )

    # 3. Refunds (~40 transactions with positive amounts and transaction_type='Refund')
    for _ in range(40):
        category, merchant, description, (low, high), pay_method = rng.choice(REFUND_TEMPLATES)
        month = rng.randint(1, 12)
        tx_date = random_date_in_month(rng, 2025, month)
        add_record(
            tx_date=tx_date,
            description=description,
            amount=rng.uniform(low, high),
            tx_type="Refund",
            payment_method=pay_method,
            category=category,
            merchant=merchant,
        )

    # 4. Uncategorised transactions (~50 rows preserved in raw data)
    for _ in range(50):
        merchant, description = rng.choice(UNCATEGORISED_TEMPLATES)
        month = rng.randint(1, 12)
        tx_date = random_date_in_month(rng, 2025, month)
        payment_method = rng.choices(PAYMENT_METHODS, weights=PAYMENT_WEIGHTS, k=1)[0]
        add_record(
            tx_date=tx_date,
            description=description,
            amount=rng.uniform(100, 2600),
            tx_type="Expense",
            payment_method=payment_method,
            category="Uncategorised",
            merchant=merchant,
        )

    # Preserve all 24 boundary rows, 40 refunds, and 50 uncategorised rows;
    # adjust the regular expense pool to reach exactly 985 unique rows (1,000 total after 15 duplicates).
    rent_boundary = [r for r in base_records if r["category"] == "Rent" or "Month-end electricity" in r["description"]]
    refunds = [r for r in base_records if r["transaction_type"] == "Refund"]
    uncat = [r for r in base_records if r["category"] == "Uncategorised"]
    regular_pool = [
        r for r in base_records
        if r["category"] != "Rent"
        and "Month-end electricity" not in r["description"]
        and r["transaction_type"] != "Refund"
        and r["category"] != "Uncategorised"
    ]
    rng.shuffle(regular_pool)

    needed_regular = 985 - (len(rent_boundary) + len(refunds) + len(uncat))
    if len(regular_pool) >= needed_regular:
        regular_pool = regular_pool[:needed_regular]
    else:
        while len(regular_pool) < needed_regular:
            month = rng.randint(1, 12)
            merchant, desc_options = rng.choice(CATEGORY_TEMPLATES["Food"]["merchants"])
            regular_pool.append(
                {
                    "transaction_date": random_date_in_month(rng, 2025, month).strftime("%Y-%m-%d"),
                    "description": rng.choice(desc_options),
                    "amount": round(rng.uniform(120, 950), 2),
                    "transaction_type": "Expense",
                    "payment_method": "UPI",
                    "category": "Food",
                    "merchant": merchant,
                }
            )

    unique_records = rent_boundary + regular_pool + refunds + uncat
    # Sort chronologically before assigning transaction_id
    unique_records.sort(key=lambda r: (r["transaction_date"], r["category"], r["merchant"]))

    for idx, rec in enumerate(unique_records, start=1):
        rec["transaction_id"] = f"TXN2025{idx:04d}"

    # 5. Inject a small controlled set of missing text values in non-key columns
    # Keep core numeric/date/type/category fields intact for Oracle & Power BI compatibility
    non_boundary_indices = [
        i for i, r in enumerate(unique_records)
        if r["category"] not in ("Rent", "Uncategorised") and r["transaction_type"] == "Expense"
    ]
    selected_indices = rng.sample(non_boundary_indices, 33)
    missing_sample = selected_indices[:18]
    dup_candidates = selected_indices[18:33]

    for idx in missing_sample[:8]:
        unique_records[idx]["merchant"] = ""
    for idx in missing_sample[8:13]:
        unique_records[idx]["description"] = ""
    for idx in missing_sample[13:18]:
        unique_records[idx]["payment_method"] = ""

    # 6. Inject 15 duplicate records (8 exact duplicates + 7 content duplicates with new IDs)
    duplicates = []
    for pos, idx in enumerate(dup_candidates):
        dup_row = dict(unique_records[idx])
        if pos >= 8:
            # Content duplicate: new transaction_id, identical transaction details
            dup_row["transaction_id"] = f"TXN2025{len(unique_records) + (pos - 7):04d}"
        duplicates.append(dup_row)

    all_records = unique_records + duplicates
    all_records.sort(key=lambda r: (r["transaction_date"], r["transaction_id"]))

    columns = [
        "transaction_id",
        "transaction_date",
        "description",
        "amount",
        "transaction_type",
        "payment_method",
        "category",
        "merchant",
    ]
    return pd.DataFrame(all_records)[columns]


def validate_datasets(expenses_df: pd.DataFrame, budgets_df: pd.DataFrame) -> dict:
    """Validate generated datasets and return summary metrics."""
    # Missing value counts (treating empty strings and NaN uniformly)
    missing_expenses = {
        col: int((expenses_df[col].isna() | (expenses_df[col].astype(str).str.strip() == "")).sum())
        for col in expenses_df.columns
    }
    missing_budgets = {
        col: int((budgets_df[col].isna() | (budgets_df[col].astype(str).str.strip() == "")).sum())
        for col in budgets_df.columns
    }

    exact_duplicates = int(expenses_df.duplicated().sum())
    content_duplicates_all = int(
        expenses_df.duplicated(
            subset=[
                "transaction_date",
                "description",
                "amount",
                "transaction_type",
                "payment_method",
                "category",
                "merchant",
            ]
        ).sum()
    )
    content_only_duplicates = content_duplicates_all - exact_duplicates

    refund_df = expenses_df[expenses_df["transaction_type"] == "Refund"]
    expense_df = expenses_df[expenses_df["transaction_type"] == "Expense"]
    uncat_df = expenses_df[expenses_df["category"] == "Uncategorised"]

    dates = pd.to_datetime(expenses_df["transaction_date"], format="%Y-%m-%d")
    first_days_present = sum(
        1 for m in range(1, 13) if f"2025-{m:02d}-01" in set(expenses_df["transaction_date"])
    )
    last_days_present = sum(
        1
        for m in range(1, 13)
        if f"2025-{m:02d}-{monthrange(2025, m)[1]:02d}" in set(expenses_df["transaction_date"])
    )

    budget_months = sorted(budgets_df["month"].unique().tolist())
    budget_categories = sorted(budgets_df["category"].unique().tolist())

    return {
        "expenses_rows": int(len(expenses_df)),
        "budgets_rows": int(len(budgets_df)),
        "min_date": dates.min().strftime("%Y-%m-%d"),
        "max_date": dates.max().strftime("%Y-%m-%d"),
        "positive_amounts_only": bool((expenses_df["amount"] > 0).all()),
        "valid_tx_types": sorted(expenses_df["transaction_type"].unique().tolist()),
        "expense_count": int(len(expense_df)),
        "refund_count": int(len(refund_df)),
        "refund_total_inr": round(float(refund_df["amount"].sum()), 2),
        "gross_expense_total_inr": round(float(expense_df["amount"].sum()), 2),
        "uncategorised_count": int(len(uncat_df)),
        "exact_duplicate_rows": exact_duplicates,
        "content_only_duplicate_rows": content_only_duplicates,
        "total_duplicate_rows": content_duplicates_all,
        "missing_expenses": missing_expenses,
        "missing_budgets": missing_budgets,
        "first_days_covered_months": first_days_present,
        "last_days_covered_months": last_days_present,
        "budget_months_count": len(budget_months),
        "budget_months": budget_months,
        "budget_categories": budget_categories,
        "category_counts": expenses_df["category"].value_counts().to_dict(),
        "payment_method_counts": expenses_df["payment_method"].replace("", "<MISSING>").value_counts().to_dict(),
    }


def main() -> None:
    rng = random.Random(RANDOM_SEED)
    RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)

    expenses_df = generate_expenses(rng)
    budgets_df = build_monthly_budgets()

    expenses_df.to_csv(EXPENSES_PATH, index=False, encoding="utf-8")
    budgets_df.to_csv(BUDGETS_PATH, index=False, encoding="utf-8")

    stats = validate_datasets(expenses_df, budgets_df)

    print("=== Dataset Generation & Validation Summary ===")
    print(f"Expenses saved to      : {EXPENSES_PATH} ({stats['expenses_rows']} rows)")
    print(f"Budgets saved to       : {BUDGETS_PATH} ({stats['budgets_rows']} rows)")
    print(f"Date range             : {stats['min_date']} to {stats['max_date']}")
    print(f"All amounts > 0        : {stats['positive_amounts_only']}")
    print(f"Transaction types      : {stats['valid_tx_types']}")
    print(f"Expense rows           : {stats['expense_count']} (INR {stats['gross_expense_total_inr']:,.2f})")
    print(f"Refund rows            : {stats['refund_count']} (INR {stats['refund_total_inr']:,.2f})")
    print(f"Uncategorised rows     : {stats['uncategorised_count']}")
    print(f"Exact duplicate rows   : {stats['exact_duplicate_rows']}")
    print(f"Content-only dup. rows : {stats['content_only_duplicate_rows']}")
    print(f"Total duplicate rows   : {stats['total_duplicate_rows']}")
    print(f"Month-start (1st) cov. : {stats['first_days_covered_months']}/12 months")
    print(f"Month-end (last) cov.  : {stats['last_days_covered_months']}/12 months")
    print(f"Budget months coverage : {stats['budget_months_count']}/12 months")
    print(f"Missing (expenses)     : {stats['missing_expenses']}")
    print(f"Missing (budgets)      : {stats['missing_budgets']}")


if __name__ == "__main__":
    main()
