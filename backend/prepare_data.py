
import os
import pandas as pd
import numpy as np

INPUT = "data/sample_business_data_v2.csv"
OUTPUT = "data/processed"

os.makedirs(OUTPUT, exist_ok=True)

df = pd.read_csv(INPUT)
df["Date"] = pd.to_datetime(df["Date"])

# 1. Basic data cleaning
df = df.drop_duplicates().copy()

for col in df.select_dtypes(include="number").columns:
    df[col] = df[col].fillna(df[col].median())

for col in df.select_dtypes(include="object").columns:
    df[col] = df[col].fillna("Unknown")

# 2. Transaction-level feature engineering
df["Year"] = df["Date"].dt.year
df["Month"] = df["Date"].dt.month
df["DayOfWeek"] = df["Date"].dt.dayofweek
df["Profit_Margin"] = (
    df["Profit"] / df["Revenue"].replace(0, np.nan)
).fillna(0)

# Save cleaned transactions
df.to_csv(f"{OUTPUT}/clean_transactions.csv", index=False)

# 3. Daily sales dataset for forecasting
daily = df.groupby("Date").agg(
    Revenue=("Revenue", "sum"),
    Units_Sold=("Units_Sold", "sum"),
    Transactions=("Transaction_ID", "count"),
    Average_Discount=("Discount", "mean")
).reset_index()

daily = daily.sort_values("Date")
daily.to_csv(f"{OUTPUT}/daily_sales.csv", index=False)

# 4. Customer features for segmentation
reference_date = df["Date"].max() + pd.Timedelta(days=1)

customers = df.groupby("Customer_ID").agg(
    Total_Revenue=("Revenue", "sum"),
    Total_Orders=("Transaction_ID", "count"),
    Total_Units=("Units_Sold", "sum"),
    Average_Order_Value=("Revenue", "mean"),
    Total_Profit=("Profit", "sum"),
    Average_Discount=("Discount", "mean"),
    Last_Purchase=("Date", "max")
).reset_index()

customers["Recency"] = (
    reference_date - customers["Last_Purchase"]
).dt.days

customers.drop(columns=["Last_Purchase"], inplace=True)
customers.to_csv(f"{OUTPUT}/customer_features.csv", index=False)

# 5. Anomaly detection dataset
anomaly_features = df[[
    "Transaction_ID",
    "Revenue",
    "Units_Sold",
    "Unit_Price",
    "Discount",
    "Cost",
    "Profit",
    "Profit_Margin"
]].copy()

anomaly_features["Anomaly_Truth"] = df["Anomaly_Truth"]

anomaly_features.to_csv(
    f"{OUTPUT}/anomaly_features.csv",
    index=False
)

print("\nPREPROCESSING COMPLETED!")
print("Clean transactions:", df.shape)
print("Daily sales:", daily.shape)
print("Customer features:", customers.shape)
print("Anomaly features:", anomaly_features.shape)
print("\nGenerated files:")

for filename in os.listdir(OUTPUT):
    print("-", filename)
