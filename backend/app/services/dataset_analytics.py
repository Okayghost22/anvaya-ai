
from pathlib import Path

import numpy as np
import pandas as pd

from sklearn.ensemble import RandomForestRegressor, IsolationForest
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import silhouette_score


def load_dataset(db, dataset_id):
    from app.models import Dataset

    dataset = db.query(Dataset).filter(
        Dataset.id == dataset_id
    ).first()

    if not dataset:
        raise ValueError("Dataset not found.")

    if not dataset.file_path:
        raise ValueError("Dataset file is not available.")

    path = Path(dataset.file_path)

    if not path.exists():
        raise ValueError("Uploaded CSV file could not be found.")

    df = pd.read_csv(path)

    if df.empty:
        raise ValueError("Dataset is empty.")

    return df


def find_column(df, candidates):
    lookup = {str(col).strip().lower(): col for col in df.columns}

    for candidate in candidates:
        if candidate.lower() in lookup:
            return lookup[candidate.lower()]

    return None


# 1. DATASET-SPECIFIC SALES FORECASTING

def forecast_dataset(df, days=7):
    date_col = find_column(
        df, ["Date", "Order_Date", "Transaction_Date", "Sales_Date"]
    )

    revenue_col = find_column(
        df, ["Revenue", "Sales", "Total_Sales", "Amount"]
    )

    if not date_col or not revenue_col:
        return {
            "available": False,
            "reason": "Forecasting requires date and revenue/sales columns."
        }

    data = df[[date_col, revenue_col]].copy()
    data[date_col] = pd.to_datetime(data[date_col], errors="coerce")
    data[revenue_col] = pd.to_numeric(
        data[revenue_col], errors="coerce"
    )

    data = data.dropna()
    data = data[data[revenue_col] >= 0]

    daily = (
        data.groupby(data[date_col].dt.normalize())[revenue_col]
        .sum()
        .sort_index()
    )

    if len(daily) < 30:
        return {
            "available": False,
            "reason": "At least 30 days of usable sales history are required."
        }

    daily = daily.asfreq("D", fill_value=0)

    history = daily.astype(float).tolist()
    dates = daily.index

    def make_features(values, date, index):
        return [
            date.day,
            date.month,
            date.dayofweek,
            date.dayofyear,
            index,
            values[-1],
            values[-7],
            values[-14],
            float(np.mean(values[-7:]))
        ]

    X, y = [], []

    for i in range(14, len(history)):
        X.append(
            make_features(history[:i], dates[i], i)
        )
        y.append(history[i])

    model = RandomForestRegressor(
        n_estimators=150,
        max_depth=12,
        random_state=42,
        n_jobs=-1
    )

    model.fit(X, y)

    results = []
    last_date = dates[-1]

    for step in range(days):
        next_date = last_date + pd.Timedelta(days=step + 1)

        features = make_features(
            history, next_date, len(history)
        )

        prediction = max(
            0.0, float(model.predict([features])[0])
        )

        history.append(prediction)

        results.append({
            "date": next_date.strftime("%Y-%m-%d"),
            "predicted_revenue": round(prediction, 2)
        })

    return {
        "available": True,
        "model": "Dataset-trained Random Forest",
        "forecast_days": days,
        "history_days": len(daily),
        "forecast": results,
        "total_projected_revenue": round(
            sum(x["predicted_revenue"] for x in results), 2
        )
    }


# 2. DATASET-SPECIFIC CUSTOMER SEGMENTATION

def segment_dataset(df):
    customer_col = find_column(
        df, ["Customer_ID", "CustomerID", "Customer", "Client_ID"]
    )

    revenue_col = find_column(
        df, ["Revenue", "Sales", "Total_Sales", "Amount"]
    )

    if not customer_col or not revenue_col:
        return {
            "available": False,
            "reason": "Customer segmentation requires customer ID and revenue columns."
        }

    data = df.copy()
    data[revenue_col] = pd.to_numeric(
        data[revenue_col], errors="coerce"
    )

    data = data.dropna(subset=[customer_col, revenue_col])

    if len(data) < 3:
        return {
            "available": False,
            "reason": "Not enough customer records for segmentation."
        }

    aggregations = {
        "Total_Revenue": (revenue_col, "sum"),
        "Total_Orders": (revenue_col, "count")
    }

    profit_col = find_column(
        data, ["Profit", "Net_Profit"]
    )

    units_col = find_column(
        data, ["Units_Sold", "Quantity", "Units"]
    )

    if profit_col:
        data[profit_col] = pd.to_numeric(
            data[profit_col], errors="coerce"
        )
        aggregations["Total_Profit"] = (profit_col, "sum")

    if units_col:
        data[units_col] = pd.to_numeric(
            data[units_col], errors="coerce"
        )
        aggregations["Total_Units"] = (units_col, "sum")

    customers = (
        data.groupby(customer_col)
        .agg(**aggregations)
        .reset_index()
    )

    feature_cols = list(aggregations.keys())

    if len(customers) < 3:
        return {
            "available": False,
            "reason": "At least 3 unique customers are required."
        }

    X = customers[feature_cols].replace(
        [np.inf, -np.inf], np.nan
    )

    X = X.fillna(X.median()).fillna(0)

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    max_k = min(5, len(customers) - 1)

    best_k = 2
    best_score = -1

    for k in range(2, max_k + 1):
        model = KMeans(
            n_clusters=k,
            random_state=42,
            n_init=10
        )

        labels = model.fit_predict(X_scaled)

        if len(set(labels)) < 2:
            continue

        score = silhouette_score(X_scaled, labels)

        if score > best_score:
            best_score = score
            best_k = k

    final_model = KMeans(
        n_clusters=best_k,
        random_state=42,
        n_init=10
    )

    customers["Segment"] = final_model.fit_predict(X_scaled)

    summary = []

    for segment_id, group in customers.groupby("Segment"):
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
            ) if "Total_Profit" in group else None
        })

    customers = customers.rename(
        columns={customer_col: "Customer_ID"}
    )

    return {
        "available": True,
        "total_customers": int(len(customers)),
        "number_of_segments": best_k,
        "silhouette_score": round(best_score, 4),
        "segments": summary,
        "customers": customers[
            ["Customer_ID", "Segment"]
        ].to_dict(orient="records")
    }


# 3. DATASET-SPECIFIC ANOMALY DETECTION

def detect_dataset_anomalies(df, limit=50):
    numeric = df.select_dtypes(include="number").copy()

    if numeric.shape[1] < 2 or len(numeric) < 20:
        return {
            "available": False,
            "reason": "Anomaly detection requires at least 20 rows and 2 numeric columns."
        }

    numeric = numeric.replace(
        [np.inf, -np.inf], np.nan
    )

    numeric = numeric.dropna(axis=1, how="all")
    numeric = numeric.fillna(numeric.median()).fillna(0)

    if numeric.shape[1] < 2:
        return {
            "available": False,
            "reason": "Not enough usable numeric features."
        }

    scaler = StandardScaler()
    X = scaler.fit_transform(numeric)

    contamination = min(0.05, max(0.01, 10 / len(df)))

    model = IsolationForest(
        n_estimators=150,
        contamination=contamination,
        random_state=42,
        n_jobs=-1
    )

    predictions = model.fit_predict(X)
    scores = model.decision_function(X)

    result = df.copy()
    result["Anomaly"] = (predictions == -1).astype(int)
    result["Anomaly_Score"] = scores

    anomalies = result[result["Anomaly"] == 1].copy()
    anomalies = anomalies.sort_values("Anomaly_Score")

    return {
        "available": True,
        "total_transactions": int(len(df)),
        "anomalies_detected": int(len(anomalies)),
        "normal_transactions": int(len(df) - len(anomalies)),
        "anomalies": anomalies.head(limit).replace(
            {np.nan: None}
        ).to_dict(orient="records")
    }
