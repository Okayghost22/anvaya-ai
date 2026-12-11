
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

records = []

for i in range(N):
    date = pd.Timestamp(np.random.choice(dates))
    product = np.random.choice(list(products.keys()))
    category, base_price = products[product]

    region = np.random.choice(regions)
    customer = np.random.choice(customers)

    units = np.random.randint(1, 10)
    growth = 1 + 0.0005 * (date - dates[0]).days
    seasonal = 1.2 if date.month in [10, 11, 12] else 1.0

    unit_price = base_price * np.random.uniform(0.9, 1.1)
    discount = np.random.choice([0, 5, 10, 15])
    revenue = units * unit_price * (1 - discount / 100)
    revenue *= growth * seasonal

    cost = revenue * np.random.uniform(0.55, 0.8)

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
        "Profit": round(revenue - cost, 2)
    })

df = pd.DataFrame(records)

# Introduce a few unusual transactions for anomaly detection
anomaly_indices = np.random.choice(df.index, 50, replace=False)
df.loc[anomaly_indices, "Revenue"] *= 5
df.loc[anomaly_indices, "Profit"] = (
    df.loc[anomaly_indices, "Revenue"]
    - df.loc[anomaly_indices, "Cost"]
)

output_dir = "data"
os.makedirs(output_dir, exist_ok=True)

output_path = os.path.join(output_dir, "sample_business_data.csv")
df.to_csv(output_path, index=False)

print("BUSINESS DATASET GENERATED!")
print("Rows:", len(df))
print("Columns:", len(df.columns))
print("Customers:", df["Customer_ID"].nunique())
print("Date range:", df["Date"].min(), "to", df["Date"].max())
print("Saved at:", output_path)
