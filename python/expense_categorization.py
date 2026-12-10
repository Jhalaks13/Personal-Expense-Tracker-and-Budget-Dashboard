"""
Rule-Based Expense Categorisation Module.

Uses simple, transparent keyword matching on transaction descriptions and
merchant names to assign one of 9 spending categories:
Food, Shopping, Rent, Travel, Healthcare, Education, Entertainment, Utilities,
or Others. Transactions that do not match any keyword rule are assigned
'Uncategorised'.
"""

import re
from typing import List, Tuple

import pandas as pd

# Ordered list of (category, keywords).
# More specific phrases (like "amazon prime" and "amazon books") are placed
# before broader keywords (like "amazon") so they match accurately.
CATEGORY_RULES: List[Tuple[str, List[str]]] = [
    (
        "Rent",
        [
            "rent",
            "nobroker",
            "nestaway",
            "landlord",
            "house rent",
        ],
    ),
    (
        "Entertainment",
        [
            "amazon prime",
            "prime video",
            "bookmyshow",
            "pvr",
            "inox",
            "netflix",
            "spotify",
            "sonyliv",
            "movie",
            "cinema",
            "imax",
            "streaming",
        ],
    ),
    (
        "Education",
        [
            "amazon books",
            "udemy",
            "coursera",
            "unacademy",
            "crossword",
            "scaler",
            "course",
            "bootcamp",
            "textbook",
            "workbook",
            "study material",
            "workshop",
            "test series",
        ],
    ),
    (
        "Healthcare",
        [
            "apollo pharmacy",
            "tata 1mg",
            "1mg",
            "pharmeasy",
            "practo",
            "lal pathlabs",
            "medplus",
            "pharmacy",
            "medicine",
            "clinic",
            "doctor",
            "blood test",
            "lab test",
            "diagnostic",
            "wellness",
        ],
    ),
    (
        "Utilities",
        [
            "airtel",
            "jio",
            "jiofiber",
            "tata power",
            "bescom",
            "indane",
            "mahanagar gas",
            "act fibernet",
            "electricity",
            "power bill",
            "broadband",
            "internet bill",
            "wi-fi",
            "lpg",
            "gas booking",
            "postpaid",
            "prepaid recharge",
            "utility",
        ],
    ),
    (
        "Travel",
        [
            "uber",
            "ola",
            "rapido",
            "metro",
            "irctc",
            "indigo",
            "redbus",
            "indianoil",
            "hpcl",
            "petrol",
            "fuel",
            "flight",
            "train ticket",
            "tatkal",
            "cab",
            "commute",
            "airport",
            "baggage",
        ],
    ),
    (
        "Food",
        [
            "swiggy",
            "zomato",
            "blinkit",
            "zepto",
            "bigbasket",
            "chai point",
            "haldiram",
            "barbeque nation",
            "dmart",
            "reliance fresh",
            "food",
            "groceries",
            "dinner",
            "lunch",
            "restaurant",
            "snacks",
            "tea",
            "dining",
        ],
    ),
    (
        "Shopping",
        [
            "amazon",
            "flipkart",
            "myntra",
            "ajio",
            "reliance digital",
            "croma",
            "nykaa",
            "decathlon",
            "meesho",
            "clothing",
            "footwear",
            "apparel",
            "gadget",
            "kitchenware",
            "sports gear",
            "personal care",
            "grooming",
            "returned item",
            "size exchange",
            "order cancellation",
        ],
    ),
    (
        "Others",
        [
            "urban company",
            "bluedart",
            "india post",
            "society maintenance",
            "local service",
            "maintenance",
            "parking",
            "courier",
            "speed post",
            "parcel",
            "laundry",
            "ironing",
            "cleaning",
            "ac service",
            "repairs",
            "key maker",
        ],
    ),
]


def categorize_transaction(description: object, merchant: object) -> str:
    """
    Assign a category using word-boundary keyword matching on merchant + description.

    Word boundaries prevent false matches such as 'jio' inside 'ajio',
    'cab' inside 'cables', or 'rent' inside 'rental'.
    Returns 'Uncategorised' when no keyword matches.
    """
    desc_text = "" if pd.isna(description) else str(description).strip().lower()
    merch_text = "" if pd.isna(merchant) else str(merchant).strip().lower()
    combined_text = f"{merch_text} {desc_text}".strip()

    if not combined_text:
        return "Uncategorised"

    for category, keywords in CATEGORY_RULES:
        for keyword in keywords:
            if re.search(rf"\b{re.escape(keyword)}\b", combined_text):
                return category

    return "Uncategorised"


def categorize_expenses(df: pd.DataFrame) -> pd.DataFrame:
    """
    Apply keyword-based categorisation to every row in an expenses DataFrame.

    Does not modify the input DataFrame in place; returns a categorised copy.
    """
    result = df.copy()
    result["category"] = [
        categorize_transaction(desc, merch)
        for desc, merch in zip(result["description"], result["merchant"])
    ]
    return result


if __name__ == "__main__":
    # Quick standalone preview using raw data without modifying raw files
    base_dir = __file__
    from pathlib import Path

    raw_path = Path(base_dir).resolve().parent.parent / "data" / "raw" / "expenses.csv"
    if raw_path.exists():
        sample_df = pd.read_csv(raw_path, keep_default_na=False)
        categorised = categorize_expenses(sample_df)
        print("Category counts after keyword rules:")
        print(categorised["category"].value_counts().to_string())
