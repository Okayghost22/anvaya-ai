
import pandas as pd

DATA_PATH = "data/sample_business_data_v2.csv"

df = pd.read_csv(DATA_PATH)
df["Date"] = pd.to_datetime(df["Date"])

print("\n========== DATASET OVERVIEW ==========")
print("Shape:", df.shape)
print("\nColumns:")
print(df.columns.tolist())

print("\n========== DATA TYPES ==========")
print(df.dtypes)

print("\n========== DATA QUALITY ==========")
print("Missing values:\n", df.isnull().sum())
print("Duplicate rows:", df.duplicated().sum())
print("Unique customers:", df["Customer_ID"].nunique())
print("Unique products:", df["Product"].nunique())

print("\n========== NUMERICAL SUMMARY ==========")
print(df.describe().round(2))

print("\n========== REVENUE BY REGION ==========")
print(df.groupby("Region")["Revenue"].sum().round(2))

print("\n========== REVENUE BY CATEGORY ==========")
print(df.groupby("Category")["Revenue"].sum().round(2))

print("\n========== MONTHLY REVENUE ==========")
monthly = df.groupby(
    df["Date"].dt.to_period("M")
)["Revenue"].sum()

print(monthly.round(2))

print("\n========== TOP 10 CUSTOMERS ==========")
print(
    df.groupby("Customer_ID")["Revenue"]
    .sum()
    .nlargest(10)
    .round(2)
)

print("\nEDA COMPLETED SUCCESSFULLY!")
