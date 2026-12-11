import os
import joblib
import numpy as np
import pandas as pd

from sklearn.ensemble import (
    RandomForestRegressor,
    HistGradientBoostingRegressor,
    IsolationForest,
)
from sklearn.cluster import KMeans
from sklearn.linear_model import Ridge
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler
from sklearn.metrics import (
    average_precision_score,
    calinski_harabasz_score,
    classification_report,
    confusion_matrix,
    davies_bouldin_score,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
    silhouette_score,
)

from app.services.ml_features import (
    add_domain_anomaly_features,
    build_forecast_feature_matrix,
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

# Historical revenue features (lagged strictly past values only)
for lag in [1, 7, 14]:
    daily[f"Revenue_Lag_{lag}"] = daily["Revenue"].shift(lag)

daily["Rolling_Mean_7"] = daily["Revenue"].shift(1).rolling(7).mean()

daily = daily.dropna().reset_index(drop=True)

features = [
    "Day",
    "Month",
    "DayOfWeek",
    "DayOfYear",
    "TimeIndex",
    "Revenue_Lag_1",
    "Revenue_Lag_7",
    "Revenue_Lag_14",
    "Rolling_Mean_7",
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
        n_jobs=-1,
    ),
    "Gradient Boosting": HistGradientBoostingRegressor(
        max_iter=200,
        learning_rate=0.08,
        max_leaf_nodes=15,
        random_state=42,
    ),
    "Ridge Trend+Seasonality": Pipeline(
        [
            ("feat", FunctionTransformer(build_forecast_feature_matrix)),
            ("scale", StandardScaler()),
            ("reg", Ridge(alpha=50.0)),
        ]
    ),
}

best_model = None
best_mae = float("inf")
forecast_results = []

for name, model in forecast_models.items():
    model.fit(X_train, y_train)
    predictions = np.maximum(0.0, model.predict(X_test))

    mae = mean_absolute_error(y_test, predictions)
    rmse = np.sqrt(mean_squared_error(y_test, predictions))
    r2 = r2_score(y_test, predictions)

    forecast_results.append({
        "Model": name,
        "MAE": mae,
        "RMSE": rmse,
        "R2": r2,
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
    "Predicted_Revenue": np.maximum(0.0, best_model.predict(X_test)),
})

forecast_output.to_csv(
    "data/processed/forecast_predictions.csv",
    index=False,
)

pd.DataFrame(forecast_results).to_csv(
    "data/processed/forecast_model_comparison.csv",
    index=False,
)

print("\nBest forecasting model saved.")

# ==================================================
# 2. CUSTOMER SEGMENTATION
# ==================================================

print("\n========== CUSTOMER SEGMENTATION ==========")

customers = pd.read_csv("data/processed/customer_features.csv")

segmentation_features = [
    "Total_Revenue",
    "Total_Orders",
    "Average_Order_Value",
]
customer_features = customers[segmentation_features]

scaler = StandardScaler()
scaled_customers = scaler.fit_transform(customer_features)

best_k = 2
best_score = -1.0
best_kmeans = None

for k in range(2, 7):
    model = KMeans(
        n_clusters=k,
        random_state=42,
        n_init=10,
    )

    labels = model.fit_predict(scaled_customers)
    score = silhouette_score(scaled_customers, labels)
    db_index = davies_bouldin_score(scaled_customers, labels)
    ch_score = calinski_harabasz_score(scaled_customers, labels)

    print(
        f"K={k}, Silhouette={score:.4f}, "
        f"Davies-Bouldin={db_index:.4f}, Calinski-Harabasz={ch_score:.2f}"
    )

    if score > best_score:
        best_score = score
        best_k = k
        best_kmeans = model

joblib.dump(best_kmeans, "models/customer_segmentation.pkl")
joblib.dump(scaler, "models/customer_scaler.pkl")

customers["Segment"] = best_kmeans.predict(scaled_customers)

customers.to_csv(
    "data/processed/customer_segments.csv",
    index=False,
)

print(f"\nBest cluster count: {best_k}")
print(f"Best silhouette score: {best_score:.4f}")
print("\nCustomer distribution:")
print(customers["Segment"].value_counts().sort_index())

# ==================================================
# 3. ANOMALY DETECTION
# ==================================================

print("\n========== ANOMALY DETECTION ==========")

anomaly_df = pd.read_csv("data/processed/anomaly_features.csv")

y_true = anomaly_df["Anomaly_Truth"].astype(int)

# Never include the ground-truth label or Transaction_ID as model features
X_anomaly = anomaly_df.drop(columns=["Transaction_ID", "Anomaly_Truth"])

X_train_val, X_test, y_train_val, y_test = train_test_split(
    X_anomaly,
    y_true,
    test_size=0.2,
    random_state=42,
    stratify=y_true,
)

anomaly_model = Pipeline(
    [
        ("domain", FunctionTransformer(add_domain_anomaly_features)),
        ("scale", StandardScaler()),
        (
            "iso",
            IsolationForest(
                n_estimators=200,
                contamination=0.005,
                random_state=42,
            ),
        ),
    ]
)

anomaly_model.fit(X_train_val)

test_raw_predictions = anomaly_model.predict(X_test)
test_pred = (test_raw_predictions == -1).astype(int)
test_scores = -anomaly_model.decision_function(X_test)

print("Held-out test transactions:", len(y_test))
print("Held-out actual anomalies:", int(y_test.sum()))
print("Held-out predicted anomalies:", int(test_pred.sum()))

print("\nHELD-OUT TEST CONFUSION MATRIX")
print(confusion_matrix(y_test, test_pred))

print("\nHELD-OUT TEST CLASSIFICATION REPORT")
print(
    classification_report(
        y_test,
        test_pred,
        target_names=["Normal", "Anomaly"],
        zero_division=0,
    )
)

print("Precision:", precision_score(y_test, test_pred, zero_division=0))
print("Recall:", recall_score(y_test, test_pred, zero_division=0))
print("F1 Score:", f1_score(y_test, test_pred, zero_division=0))
print("ROC-AUC:", round(roc_auc_score(y_test, test_scores), 4))
print("PR-AUC:", round(average_precision_score(y_test, test_scores), 4))

joblib.dump(anomaly_model, "models/anomaly_detection.pkl")

all_raw_predictions = anomaly_model.predict(X_anomaly)
all_pred = (all_raw_predictions == -1).astype(int)

anomaly_results = anomaly_df[["Transaction_ID"]].copy()
anomaly_results["Actual_Anomaly"] = y_true
anomaly_results["Predicted_Anomaly"] = all_pred

anomaly_results.to_csv(
    "data/processed/anomaly_predictions.csv",
    index=False,
)

print("\nAnomaly model and predictions saved successfully.")
