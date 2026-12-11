
from pathlib import Path
from functools import lru_cache

import joblib
import numpy as np
import pandas as pd


BASE_DIR = Path(__file__).resolve().parents[2]
MODEL_DIR = BASE_DIR / "models"
DATA_DIR = BASE_DIR / "data" / "processed"


@lru_cache(maxsize=4)
def load_model(name):
    path = MODEL_DIR / name

    if not path.exists():
        raise FileNotFoundError(f"Model not found: {path}")

    return joblib.load(path)


@lru_cache(maxsize=4)
def _load_cached_csv(name: str):
    path = DATA_DIR / name

    if not path.exists():
        raise FileNotFoundError(f"Dataset not found: {path}")

    return pd.read_csv(path)


def load_data(name):
    return _load_cached_csv(name).copy()


# 1. SALES FORECASTING
def forecast_sales(days=7):

    if not 1 <= days <= 30:
        raise ValueError("Forecast days must be between 1 and 30")

    model = load_model("sales_forecast.pkl")
    df = load_data("daily_sales.csv")

    df["Date"] = pd.to_datetime(df["Date"])
    df = df.sort_values("Date").reset_index(drop=True)

    history = df["Revenue"].astype(float).tolist()
    last_date = df["Date"].iloc[-1]

    results = []

    for step in range(days):

        forecast_date = last_date + pd.Timedelta(days=step + 1)

        features = pd.DataFrame([{
            "Day": forecast_date.day,
            "Month": forecast_date.month,
            "DayOfWeek": forecast_date.dayofweek,
            "DayOfYear": forecast_date.dayofyear,
            "TimeIndex": len(history),
            "Revenue_Lag_1": history[-1],
            "Revenue_Lag_7": history[-7],
            "Revenue_Lag_14": history[-14],
            "Rolling_Mean_7": np.mean(history[-7:])
        }])

        prediction = float(model.predict(features)[0])
        prediction = max(0, prediction)

        history.append(prediction)

        results.append({
            "date": forecast_date.strftime("%Y-%m-%d"),
            "predicted_revenue": round(prediction, 2)
        })

    return {
        "forecast_days": days,
        "model": "Random Forest",
        "forecast": results
    }


# 2. CUSTOMER SEGMENTATION
def segment_customers():

    model = load_model("customer_segmentation.pkl")
    scaler = load_model("customer_scaler.pkl")

    df = load_data("customer_features.csv")

    feature_columns = list(scaler.feature_names_in_)

    X = df[feature_columns]
    X_scaled = scaler.transform(X)

    df["Segment"] = model.predict(X_scaled)

    summary = []

    for segment_id, group in df.groupby("Segment"):

        summary.append({
            "segment": int(segment_id),
            "customer_count": int(len(group)),
            "average_revenue": round(
                float(group["Total_Revenue"].mean()), 2
            ),
            "average_orders": round(
                float(group["Total_Orders"].mean()), 2
            ),
            "average_profit": round(
                float(group["Total_Profit"].mean()), 2
            )
        })

    return {
        "total_customers": len(df),
        "segments": summary,
        "customers": df[["Customer_ID", "Segment"]].to_dict(
            orient="records"
        )
    }


@lru_cache(maxsize=1)
def _compute_static_anomalies():
    model = load_model("anomaly_detection.pkl")

    df = load_data("clean_transactions.csv")

    feature_columns = list(model.feature_names_in_)
    X = df[feature_columns]

    predictions = model.predict(X)
    scores = model.decision_function(X)

    df["Anomaly"] = (predictions == -1).astype(int)
    df["Anomaly_Score"] = scores

    anomalies = df[df["Anomaly"] == 1].copy()

    anomalies = anomalies.sort_values("Anomaly_Score")

    output_columns = [
        "Transaction_ID",
        "Revenue",
        "Profit",
        "Anomaly_Score"
    ]

    if "Date" in anomalies.columns:
        anomalies["Date"] = pd.to_datetime(
            anomalies["Date"]
        ).dt.strftime("%Y-%m-%d")

        output_columns.insert(1, "Date")

    return {
        "total_transactions": int(len(df)),
        "anomalies_detected": int(len(anomalies)),
        "normal_transactions": int(len(df) - len(anomalies)),
        "all_anomalies": anomalies[output_columns].to_dict(orient="records"),
    }


# 3. ANOMALY DETECTION
def detect_anomalies(limit=50):

    if not 1 <= limit <= 500:
        raise ValueError("Limit must be between 1 and 500")

    cached = _compute_static_anomalies()
    return {
        "total_transactions": cached["total_transactions"],
        "anomalies_detected": cached["anomalies_detected"],
        "normal_transactions": cached["normal_transactions"],
        "anomalies": cached["all_anomalies"][:limit],
    }
