
import os
import joblib
import numpy as np
import pandas as pd

from sklearn.ensemble import (
    RandomForestRegressor,
    HistGradientBoostingRegressor,
    IsolationForest
)
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score,
    silhouette_score
)

os.makedirs("models", exist_ok=True)
os.makedirs("data/processed", exist_ok=True)

# ==================================================
# 1. SALES FORECASTING
# ==================================================

print("\n========== SALES FORECASTING ==========")

daily = pd.read_csv("data/processed/daily_sales.csv")
daily["Date"] = pd.to_datetime(daily["Date"])
daily = daily.sort_values("Date").reset_index(drop=True)

# Time-based feature engineering
daily["Day"] = daily["Date"].dt.day
daily["Month"] = daily["Date"].dt.month
daily["DayOfWeek"] = daily["Date"].dt.dayofweek
daily["DayOfYear"] = daily["Date"].dt.dayofyear
daily["TimeIndex"] = np.arange(len(daily))

# Historical revenue features
for lag in [1, 7, 14]:
    daily[f"Revenue_Lag_{lag}"] = daily["Revenue"].shift(lag)

daily["Rolling_Mean_7"] = (
    daily["Revenue"].shift(1).rolling(7).mean()
)

daily = daily.dropna().reset_index(drop=True)

features = [
    "Day", "Month", "DayOfWeek", "DayOfYear",
    "TimeIndex", "Revenue_Lag_1", "Revenue_Lag_7",
    "Revenue_Lag_14", "Rolling_Mean_7"
]

X = daily[features]
y = daily["Revenue"]

# Chronological 80/20 split
split = int(len(daily) * 0.8)

X_train, X_test = X.iloc[:split], X.iloc[split:]
y_train, y_test = y.iloc[:split], y.iloc[split:]

forecast_models = {
    "Random Forest": RandomForestRegressor(
        n_estimators=200,
        max_depth=12,
        random_state=42,
        n_jobs=-1
    ),
    "Gradient Boosting": HistGradientBoostingRegressor(
        max_iter=200,
        learning_rate=0.08,
        max_leaf_nodes=15,
        random_state=42
    )
}

best_model = None
best_mae = float("inf")
forecast_results = []

for name, model in forecast_models.items():
    model.fit(X_train, y_train)
    predictions = model.predict(X_test)

    mae = mean_absolute_error(y_test, predictions)
    rmse = np.sqrt(mean_squared_error(y_test, predictions))
    r2 = r2_score(y_test, predictions)

    forecast_results.append({
        "Model": name,
        "MAE": mae,
        "RMSE": rmse,
        "R2": r2
    })

    print(f"\n{name}")
    print(f"MAE:  {mae:.2f}")
    print(f"RMSE: {rmse:.2f}")
    print(f"R2:   {r2:.4f}")

    if mae < best_mae:
        best_mae = mae
        best_model = model

joblib.dump(best_model, "models/sales_forecast.pkl")

forecast_output = pd.DataFrame({
    "Date": daily["Date"].iloc[split:],
    "Actual_Revenue": y_test.values,
    "Predicted_Revenue": best_model.predict(X_test)
})

forecast_output.to_csv(
    "data/processed/forecast_predictions.csv",
    index=False
)

pd.DataFrame(forecast_results).to_csv(
    "data/processed/forecast_model_comparison.csv",
    index=False
)

print("\nBest forecasting model saved.")

# ==================================================
# 2. CUSTOMER SEGMENTATION
# ==================================================

print("\n========== CUSTOMER SEGMENTATION ==========")

customers = pd.read_csv(
    "data/processed/customer_features.csv"
)

customer_ids = customers["Customer_ID"]

customer_features = customers.drop(
    columns=["Customer_ID"]
)

scaler = StandardScaler()
scaled_customers = scaler.fit_transform(customer_features)

# Find the best cluster count using silhouette score
best_k = 2
best_score = -1
best_kmeans = None

for k in range(2, 7):
    model = KMeans(
        n_clusters=k,
        random_state=42,
        n_init=10
    )

    labels = model.fit_predict(scaled_customers)
    score = silhouette_score(scaled_customers, labels)

    print(f"K={k}, Silhouette Score={score:.4f}")

    if score > best_score:
        best_score = score
        best_k = k
        best_kmeans = model

joblib.dump(best_kmeans, "models/customer_segmentation.pkl")
joblib.dump(scaler, "models/customer_scaler.pkl")

customers["Segment"] = best_kmeans.predict(scaled_customers)

customers.to_csv(
    "data/processed/customer_segments.csv",
    index=False
)

print(f"\nBest cluster count: {best_k}")
print(f"Best silhouette score: {best_score:.4f}")
print("\nCustomer distribution:")
print(customers["Segment"].value_counts().sort_index())

# ==================================================
# 3. ANOMALY DETECTION
# ==================================================


print("\n========== ANOMALY DETECTION ==========")

from sklearn.metrics import (
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix,
    classification_report
)

anomaly_df = pd.read_csv("data/processed/anomaly_features.csv")

y_true = anomaly_df["Anomaly_Truth"].astype(int)

# Never include the ground-truth label as a model feature
X_anomaly = anomaly_df.drop(
    columns=["Transaction_ID", "Anomaly_Truth"]
)

anomaly_model = IsolationForest(
    contamination=0.005,
    random_state=42
)

raw_predictions = anomaly_model.fit_predict(X_anomaly)

# Isolation Forest: -1 = anomaly, 1 = normal
y_pred = (raw_predictions == -1).astype(int)

print("Total transactions:", len(y_true))
print("Actual anomalies:", y_true.sum())
print("Predicted anomalies:", y_pred.sum())

print("\nCONFUSION MATRIX")
print(confusion_matrix(y_true, y_pred))

print("\nCLASSIFICATION REPORT")
print(classification_report(
    y_true,
    y_pred,
    target_names=["Normal", "Anomaly"],
    zero_division=0
))

print("Precision:", precision_score(y_true, y_pred, zero_division=0))
print("Recall:", recall_score(y_true, y_pred, zero_division=0))
print("F1 Score:", f1_score(y_true, y_pred, zero_division=0))

joblib.dump(
    anomaly_model,
    "models/anomaly_detection.pkl"
)


anomaly_results = anomaly_df[["Transaction_ID"]].copy()

anomaly_results["Actual_Anomaly"] = y_true
anomaly_results["Predicted_Anomaly"] = y_pred

anomaly_results.to_csv(
    "data/processed/anomaly_predictions.csv",
    index=False
)

print("\nAnomaly predictions saved successfully.")


