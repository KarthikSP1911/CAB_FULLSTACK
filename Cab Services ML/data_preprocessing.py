"""
preprocessing.py — Production preprocessing module for NCR Ride Bookings dataset.

Exposes a single `preprocess()` function that transforms raw CSV data into a
clean, feature-engineered DataFrame ready for machine learning modeling.
"""

from pathlib import Path

import numpy as np
import pandas as pd


# ---------------------------------------------------------------------------
# Configuration constants
# ---------------------------------------------------------------------------
DATASET_PATH = Path(__file__).resolve().parent / "dataset" / "ncr_ride_bookings.csv"

COLS_TO_DROP = [
    "Cancelled Rides by Customer",
    "Reason for cancelling by Customer",
    "Cancelled Rides by Driver",
    "Driver Cancellation Reason",
    "Incomplete Rides",
    "Incomplete Rides Reason",
    "Avg VTAT",
    "Avg CTAT",
    "Booking ID",
    "Customer ID",
    "Pickup Location",
    "Drop Location",
]

PAYMENT_MAPPING = {
    "UPI": "Wallet",
    "Uber Wallet": "Wallet",
    "Credit Card": "Card",
    "Debit Card": "Card",
    "Cash": "Cash",
}

BOOKING_STATUS_MAPPING = {
    "Completed": "Completed",
    "Cancelled by Customer": "Cancelled",
    "Cancelled by Driver": "Cancelled",
    "No Driver Found": "Incomplete",
    "Incomplete": "Incomplete",
}

FINAL_FEATURE_ORDER = [
    "Ride Distance",
    "Vehicle Type",
    "Booking Status",
    "Payment Method",
    "Customer Rating",
    "Driver Ratings",
    "Hour",
    "Time_Block",
    "Weekday",
    "Is_Weekend",
    "Month",
    "Surge",
    "Booking Value",  # target — kept last for convenience
]


# ---------------------------------------------------------------------------
# Core preprocessing function
# ---------------------------------------------------------------------------
def preprocess(csv_path: str | Path | None = None) -> pd.DataFrame:
    """Load raw NCR ride-bookings CSV and return a cleaned, feature-engineered
    DataFrame suitable for modelling.

    Parameters
    ----------
    csv_path : str | Path | None
        Path to the raw CSV. Defaults to the packaged dataset location.

    Returns
    -------
    pd.DataFrame
        Cleaned data with columns in ``FINAL_FEATURE_ORDER``.
    """
    path = Path(csv_path) if csv_path is not None else DATASET_PATH
    df = pd.read_csv(path)

    # --- Drop irrelevant columns ---
    df.drop(columns=COLS_TO_DROP, inplace=True, errors="ignore")

    # --- Datetime feature extraction ---
    df["Date"] = pd.to_datetime(df["Date"])
    df["Time"] = pd.to_datetime(df["Time"], format="%H:%M:%S")
    df["Hour"] = df["Time"].dt.hour
    df["Time_Block"] = df["Hour"] // 4          # 6 segments of day
    df["Weekday"] = df["Date"].dt.weekday
    df["Month"] = df["Date"].dt.month
    df["Is_Weekend"] = df["Weekday"].isin([5, 6]).astype(int)
    df.drop(columns=["Date", "Time"], inplace=True)

    # --- Drop rows missing target / key numeric ---
    df = df[df["Booking Value"].notna()]
    df = df[df["Ride Distance"].notna()]

    # --- Surge feature engineering ---
    df["price_per_km"] = df["Booking Value"] / (df["Ride Distance"] + 1e-5)
    base_rate = df.groupby(["Vehicle Type", "Hour"])["price_per_km"].median()
    df["base_rate"] = df.set_index(["Vehicle Type", "Hour"]).index.map(base_rate)
    df["base_rate"] = df["base_rate"].fillna(df["price_per_km"].median())
    df["Surge"] = df["price_per_km"] / df["base_rate"]
    df["Surge"] = df["Surge"].clip(0.5, 3)
    df.drop(columns=["price_per_km", "base_rate"], inplace=True, errors="ignore")

    # --- Payment Method consolidation ---
    df["Payment Method"] = df["Payment Method"].map(PAYMENT_MAPPING)
    df["Payment Method"] = df["Payment Method"].fillna(
        df["Payment Method"].mode()[0]
    )

    # --- Driver Ratings ---
    df["Driver Ratings"] = df["Driver Ratings"].round()
    df["Driver Ratings"] = df["Driver Ratings"].fillna(df["Driver Ratings"].mode()[0])
    df["Driver Ratings"] = df["Driver Ratings"].astype(int)

    # --- Customer Rating ---
    df["Customer Rating"] = df["Customer Rating"].round()
    df["Customer Rating"] = df["Customer Rating"].fillna(
        df["Customer Rating"].mode()[0]
    )
    df["Customer Rating"] = df["Customer Rating"].astype(int)

    # --- Booking Status consolidation ---
    df["Booking Status"] = df["Booking Status"].map(BOOKING_STATUS_MAPPING)
    df["Booking Status"] = df["Booking Status"].fillna(
        df["Booking Status"].mode()[0]
    )

    # --- Outlier capping (IQR) on Booking Value ---
    Q1 = df["Booking Value"].quantile(0.25)
    Q3 = df["Booking Value"].quantile(0.75)
    IQR = Q3 - Q1
    lower_bound = Q1 - 1.5 * IQR
    upper_bound = Q3 + 1.5 * IQR
    df["Booking Value"] = df["Booking Value"].clip(lower_bound, upper_bound)

    # --- Final column selection & ordering ---
    df = df[[c for c in FINAL_FEATURE_ORDER if c in df.columns]]

    df.reset_index(drop=True, inplace=True)
    return df
