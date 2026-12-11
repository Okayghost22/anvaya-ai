
import numpy as np
import pandas as pd

from sklearn.ensemble import RandomForestRegressor, HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

df = pd.read_csv("data/processed/daily_sales.csv")
df["Date"] = pd.to_datetime(df["Date"])

# Aggregate daily revenue into weekly revenue
weekly = (
    df.set_index("Date")["Revenue"]
    .resample("W")
    .sum()
    .reset_index()
)

weekly.columns = ["Date", "Revenue"]

# Feature engineering
weekly["Week"] = weekly["Date"].dt.isocalendar().week.astype(int)
weekly["Month"] = weekly["Date"].dt.month
weekly["TimeIndex"] = np.arange(len(weekly))

for lag in [1, 2, 3, 4]:
    weekly[f"Lag_{lag}"] = weekly["Revenue"].shift(lag)

weekly["Rolling_Mean_4"] = (
    weekly["Revenue"].shift(1).rolling(4).mean()
)

weekly = weekly.dropna().reset_index(drop=True)

features = [
    "Week", "Month", "TimeIndex",
    "Lag_1", "Lag_2", "Lag_3", "Lag_4",
    "Rolling_Mean_4"
]

X = weekly[features]
y = weekly["Revenue"]

split = int(len(weekly) * 0.8)

X_train, X_test = X.iloc[:split], X.iloc[split:]
y_train, y_test = y.iloc[:split], y.iloc[split:]

models = {
    "Random Forest": RandomForestRegressor(
        n_estimators=300,
        max_depth=8,
        random_state=42,
        n_jobs=-1
    ),
    "Gradient Boosting": HistGradientBoostingRegressor(
        max_iter=200,
        learning_rate=0.05,
        random_state=42
    )
}

# Simple baseline: predict previous week's revenue
baseline = X_test["Lag_1"].values

print("\nBASELINE")
print("MAE:", mean_absolute_error(y_test, baseline))
print("R2:", r2_score(y_test, baseline))

print("\nMODEL COMPARISON")

for name, model in models.items():
    model.fit(X_train, y_train)
    predictions = model.predict(X_test)

    print(f"\n{name}")
    print("MAE:", round(mean_absolute_error(y_test, predictions), 2))
    print("RMSE:", round(np.sqrt(mean_squared_error(y_test, predictions)), 2))
    print("R2:", round(r2_score(y_test, predictions), 4))

print("\nWEEKLY FORECASTING EXPERIMENT COMPLETED!")
