
import os
import numpy as np
import pandas as pd

np.random.seed(42)

N = 10000
dates = pd.date_range("2024-01-01", "2025-12-31")

products = {
    "Laptop": ("Electronics", 65000),
    "Phone": ("Electronics", 25000),
    "Headphones": ("Accessories", 3000),
    "Keyboard": ("Accessories", 1800),
    "Chair": ("Furniture", 8000),
    "Table": ("Furniture", 12000),
    "Monitor": ("Electronics", 15000),
    "Mouse": ("Accessories", 900)
}

regions = ["North", "South", "East", "West"]
customers = [f"CUST_{i:03d}" for i in range(1, 151)]

# Distribute transactions across dates
weights = []

for date in dates:
    weekday_factor = 1.15 if date.dayofweek in [5, 6] else 1.0
    seasonal_factor = 1.25 if date.month in [10, 11, 12] else 1.0
    weights.append(weekday_factor * seasonal_factor)

weights = np.array(weights)
weights /= weights.sum()

transaction_dates = np.random.choice(
    dates,
    size=N,
    p=weights
)

daily_counts = pd.Series(transaction_dates).value_counts()

records = []

for i, date in enumerate(transaction_dates):
    date = pd.Timestamp(date)

    product = np.random.choice(list(products.keys()))
    category, base_price = products[product]

    region = np.random.choice(regions)
    customer = np.random.choice(customers)

    units = np.random.randint(1, 10)
    discount = np.random.choice([0, 5, 10, 15])

    day_index = (date - dates[0]).days

    # Learnable growth and seasonal patterns
    growth = 1 + 0.0005 * day_index
    yearly_seasonality = (
        1 + 0.12 * np.sin(2 * np.pi * date.dayofyear / 365.25)
    )
    weekly_factor = (
        1.15 if date.dayofweek in [5, 6] else 1.0
    )
    monthly_factor = (
        1.25 if date.month in [10, 11, 12] else 1.0
    )

    # Controlled transaction-level variation
    noise = np.random.lognormal(mean=0, sigma=0.12)

    unit_price = base_price * np.random.uniform(0.98, 1.02)

    revenue = (
        units
        * unit_price
        * (1 - discount / 100)
        * growth
        * yearly_seasonality
        * weekly_factor
        * monthly_factor
        * noise
    )

    cost = revenue * np.random.uniform(0.55, 0.75)

    records.append({
        "Transaction_ID": f"TXN_{i+1:05d}",
        "Date": date,
        "Customer_ID": customer,
        "Product": product,
        "Category": category,
        "Region": region,
        "Units_Sold": units,
        "Unit_Price": round(unit_price, 2),
        "Discount": discount,
        "Revenue": round(revenue, 2),
        "Cost": round(cost, 2),
        "Profit": round(revenue - cost, 2),
        "Anomaly_Truth": 0
    })

df = pd.DataFrame(records)

# Inject exactly 50 known anomalies
anomaly_indices = np.random.choice(
    df.index,
    size=50,
    replace=False
)

df.loc[anomaly_indices, "Revenue"] *= 5

df.loc[anomaly_indices, "Profit"] = (
    df.loc[anomaly_indices, "Revenue"]
    - df.loc[anomaly_indices, "Cost"]
)

df.loc[anomaly_indices, "Anomaly_Truth"] = 1

# Save without overwriting V1
os.makedirs("data", exist_ok=True)

output_path = "data/sample_business_data_v2.csv"
df.to_csv(output_path, index=False)

print("\nV2 BUSINESS DATASET GENERATED!")
print("Rows:", len(df))
print("Columns:", len(df.columns))
print("Customers:", df["Customer_ID"].nunique())
print("Date range:", df["Date"].min(), "to", df["Date"].max())
print("Known anomalies:", int(df["Anomaly_Truth"].sum()))
print("Saved:", output_path)
