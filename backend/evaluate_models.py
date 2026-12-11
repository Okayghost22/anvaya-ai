"""Reproducible Phase 5.2 ML evaluation script (non-destructive).

Evaluates Forecasting, Customer Segmentation, and Anomaly Detection models
using chronological / stratified train-validation-test splits with zero target leakage.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import (
    HistGradientBoostingRegressor,
    IsolationForest,
    RandomForestRegressor,
)
from sklearn.linear_model import HuberRegressor, Ridge
from sklearn.metrics import (
    average_precision_score,
    calinski_harabasz_score,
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
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, PowerTransformer, StandardScaler

from app.services.ml_features import (
    add_domain_anomaly_features,
    build_forecast_feature_matrix,
)


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data" / "processed"


def safe_mape(y_true, y_pred) -> float:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    mask = y_true != 0
    if not np.any(mask):
        return 0.0
    return float(np.mean(np.abs((y_true[mask] - y_pred[mask]) / y_true[mask])) * 100.0)


def safe_smape(y_true, y_pred) -> float:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    denom = np.abs(y_true) + np.abs(y_pred)
    mask = denom != 0
    if not np.any(mask):
        return 0.0
    return float(
        np.mean(2.0 * np.abs(y_pred[mask] - y_true[mask]) / denom[mask]) * 100.0
    )


def regression_metrics(y_true, y_pred) -> dict:
    return {
        "mae": round(float(mean_absolute_error(y_true, y_pred)), 2),
        "rmse": round(float(np.sqrt(mean_squared_error(y_true, y_pred))), 2),
        "r2": round(float(r2_score(y_true, y_pred)), 4),
        "mape_pct": round(safe_mape(y_true, y_pred), 2),
        "smape_pct": round(safe_smape(y_true, y_pred), 2),
    }


def evaluate_forecasting() -> dict:
    daily = pd.read_csv(DATA_DIR / "daily_sales.csv")
    daily["Date"] = pd.to_datetime(daily["Date"])
    daily = daily.sort_values("Date").reset_index(drop=True)

    daily["Day"] = daily["Date"].dt.day
    daily["Month"] = daily["Date"].dt.month
    daily["DayOfWeek"] = daily["Date"].dt.dayofweek
    daily["DayOfYear"] = daily["Date"].dt.dayofyear
    daily["TimeIndex"] = np.arange(len(daily))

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

    # Chronological 60 / 20 / 20 split (train / val / test)
    n = len(daily)
    train_end = int(n * 0.6)
    val_end = int(n * 0.8)

    X_train, y_train = X.iloc[:train_end], y.iloc[:train_end]
    X_val, y_val = X.iloc[train_end:val_end], y.iloc[train_end:val_end]
    X_train_full, y_train_full = X.iloc[:val_end], y.iloc[:val_end]
    X_test, y_test = X.iloc[val_end:], y.iloc[val_end:]

    candidates = {
        "Naive (Lag 1)": None,
        "Seasonal Naive (Lag 7)": None,
        "Moving Average (7d)": None,
        "Random Forest (Baseline)": RandomForestRegressor(
            n_estimators=200, max_depth=12, random_state=42, n_jobs=-1
        ),
        "HistGradientBoosting (Baseline)": HistGradientBoostingRegressor(
            max_iter=200, learning_rate=0.08, max_leaf_nodes=15, random_state=42
        ),
        "Ridge Trend+Seasonality (alpha=10)": Pipeline(
            [
                ("feat", FunctionTransformer(build_forecast_feature_matrix)),
                ("scale", StandardScaler()),
                ("reg", Ridge(alpha=10.0)),
            ]
        ),
        "Ridge Trend+Seasonality (alpha=50)": Pipeline(
            [
                ("feat", FunctionTransformer(build_forecast_feature_matrix)),
                ("scale", StandardScaler()),
                ("reg", Ridge(alpha=50.0)),
            ]
        ),
        "Huber Trend+Seasonality": Pipeline(
            [
                ("feat", FunctionTransformer(build_forecast_feature_matrix)),
                ("scale", StandardScaler()),
                ("reg", HuberRegressor(max_iter=1000, alpha=10.0)),
            ]
        ),
    }

    val_results = {}
    for name, model in candidates.items():
        if name == "Naive (Lag 1)":
            preds = X_val["Revenue_Lag_1"].to_numpy()
        elif name == "Seasonal Naive (Lag 7)":
            preds = X_val["Revenue_Lag_7"].to_numpy()
        elif name == "Moving Average (7d)":
            preds = X_val["Rolling_Mean_7"].to_numpy()
        else:
            model.fit(X_train, y_train)
            preds = np.maximum(0.0, model.predict(X_val))
        val_results[name] = regression_metrics(y_val, preds)

    # Evaluate on held-out 20% test set using 80/20 chronological split (matching baseline split)
    test_results = {}
    for name, model in candidates.items():
        if name == "Naive (Lag 1)":
            preds = X_test["Revenue_Lag_1"].to_numpy()
        elif name == "Seasonal Naive (Lag 7)":
            preds = X_test["Revenue_Lag_7"].to_numpy()
        elif name == "Moving Average (7d)":
            preds = X_test["Rolling_Mean_7"].to_numpy()
        else:
            model.fit(X_train_full, y_train_full)
            preds = np.maximum(0.0, model.predict(X_test))
        test_results[name] = regression_metrics(y_test, preds)

    # Also evaluate multi-step 7-day recursive forecasting across non-overlapping 7-day windows in test
    recursive_results = {}
    for name in [
        "Seasonal Naive (Lag 7)",
        "Random Forest (Baseline)",
        "Ridge Trend+Seasonality (alpha=50)",
    ]:
        all_actual = []
        all_pred = []
        # Fit once on 80% train_full
        fitted = None
        if name != "Seasonal Naive (Lag 7)":
            fitted = candidates[name]
            fitted.fit(X_train_full, y_train_full)

        # Evaluate rolling 7-day horizons starting at each week in test
        full_history = daily["Revenue"].tolist()
        for start_idx in range(val_end, len(daily) - 6, 7):
            hist = full_history[:start_idx]
            for step in range(7):
                row_idx = start_idx + step
                row = daily.iloc[row_idx]
                if name == "Seasonal Naive (Lag 7)":
                    pred = hist[-7]
                else:
                    feat_row = pd.DataFrame(
                        [
                            {
                                "Day": int(row["Day"]),
                                "Month": int(row["Month"]),
                                "DayOfWeek": int(row["DayOfWeek"]),
                                "DayOfYear": int(row["DayOfYear"]),
                                "TimeIndex": int(row["TimeIndex"]),
                                "Revenue_Lag_1": hist[-1],
                                "Revenue_Lag_7": hist[-7],
                                "Revenue_Lag_14": hist[-14],
                                "Rolling_Mean_7": float(np.mean(hist[-7:])),
                            }
                        ]
                    )
                    pred = max(0.0, float(fitted.predict(feat_row)[0]))
                hist.append(pred)
                all_actual.append(float(row["Revenue"]))
                all_pred.append(pred)
        recursive_results[name] = regression_metrics(all_actual, all_pred)

    return {
        "total_rows": len(daily),
        "train_rows_60pct": len(X_train),
        "val_rows_20pct": len(X_val),
        "train_full_rows_80pct": len(X_train_full),
        "test_rows_20pct": len(X_test),
        "date_range": [str(daily["Date"].min().date()), str(daily["Date"].max().date())],
        "test_start_date": str(daily["Date"].iloc[val_end].date()),
        "validation_metrics": val_results,
        "test_metrics_80_20": test_results,
        "recursive_7day_test_metrics": recursive_results,
    }


def evaluate_segmentation() -> dict:
    customers = pd.read_csv(DATA_DIR / "customer_features.csv")
    all_cols = [c for c in customers.columns if c != "Customer_ID"]
    core_rfm_cols = ["Total_Revenue", "Total_Orders", "Average_Order_Value", "Recency"]
    value_cols = ["Total_Revenue", "Total_Orders", "Average_Order_Value"]

    configs = {
        "Baseline (7 features, StandardScaler)": (all_cols, StandardScaler()),
        "Baseline (7 features, PowerTransformer+StandardScaler)": (
            all_cols,
            Pipeline([("power", PowerTransformer()), ("scale", StandardScaler())]),
        ),
        "RFM 4 features (StandardScaler)": (core_rfm_cols, StandardScaler()),
        "Core Value 3 features (StandardScaler)": (value_cols, StandardScaler()),
        "Core Value 3 features (PowerTransformer+StandardScaler)": (
            value_cols,
            Pipeline([("power", PowerTransformer()), ("scale", StandardScaler())]),
        ),
    }

    summary = {}
    for cfg_name, (cols, scaler) in configs.items():
        X = customers[cols]
        X_scaled = scaler.fit_transform(X)
        k_scores = []
        for k in range(2, 7):
            km = KMeans(n_clusters=k, random_state=42, n_init=10)
            labels = km.fit_predict(X_scaled)
            sil = float(silhouette_score(X_scaled, labels))
            db = float(davies_bouldin_score(X_scaled, labels))
            ch = float(calinski_harabasz_score(X_scaled, labels))
            counts = pd.Series(labels).value_counts().sort_index().to_dict()
            k_scores.append(
                {
                    "k": k,
                    "silhouette": round(sil, 4),
                    "davies_bouldin": round(db, 4),
                    "calinski_harabasz": round(ch, 2),
                    "cluster_sizes": {int(c): int(v) for c, v in counts.items()},
                }
            )
        summary[cfg_name] = {
            "features": cols,
            "k_metrics": k_scores,
        }

    # Compute cluster business profiles for Core Value 3 features (k=2)
    core_scaler = StandardScaler()
    X_core = core_scaler.fit_transform(customers[value_cols])
    km_core = KMeans(n_clusters=2, random_state=42, n_init=10)
    customers_profile = customers.copy()
    customers_profile["Segment"] = km_core.fit_predict(X_core)
    cluster_profiles = (
        customers_profile.groupby("Segment")[
            ["Total_Revenue", "Total_Orders", "Average_Order_Value", "Total_Profit", "Recency"]
        ]
        .mean()
        .round(2)
        .to_dict(orient="index")
    )

    return {
        "total_customers": len(customers),
        "feature_summary": customers[all_cols].describe().round(2).to_dict(),
        "configurations": summary,
        "core_k2_cluster_profiles_mean": {
            int(k): v for k, v in cluster_profiles.items()
        },
    }


def anomaly_metrics(y_true, y_pred, scores=None) -> dict:
    cm = confusion_matrix(y_true, y_pred).tolist()
    result = {
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "predicted_anomalies": int(np.sum(y_pred)),
        "confusion_matrix": cm,
    }
    if scores is not None:
        result["roc_auc"] = round(float(roc_auc_score(y_true, scores)), 4)
        result["pr_auc"] = round(float(average_precision_score(y_true, scores)), 4)
    return result


def evaluate_anomaly_detection() -> dict:
    df = pd.read_csv(DATA_DIR / "anomaly_features.csv")
    y = df["Anomaly_Truth"].astype(int).to_numpy()

    raw_feature_cols = [
        "Revenue",
        "Units_Sold",
        "Unit_Price",
        "Discount",
        "Cost",
        "Profit",
        "Profit_Margin",
    ]
    X_all = df[raw_feature_cols]

    # Stratified 60 / 20 / 20 split (train / val / test)
    X_train_val, X_test, y_train_val, y_test = train_test_split(
        X_all, y, test_size=0.2, random_state=42, stratify=y
    )
    X_train, X_val, y_train, y_val = train_test_split(
        X_train_val, y_train_val, test_size=0.25, random_state=42, stratify=y_train_val
    )

    # 1. Baseline IsolationForest (raw features, contamination=0.005)
    baseline_if = IsolationForest(contamination=0.005, random_state=42)
    baseline_if.fit(X_train)
    val_base_pred = (baseline_if.predict(X_val) == -1).astype(int)
    val_base_score = -baseline_if.decision_function(X_val)

    # Fit on train+val for final test comparison
    baseline_if_tv = IsolationForest(contamination=0.005, random_state=42)
    baseline_if_tv.fit(X_train_val)
    test_base_pred = (baseline_if_tv.predict(X_test) == -1).astype(int)
    test_base_score = -baseline_if_tv.decision_function(X_test)

    # 2. Statistical Baseline: Robust Z-score (MAD) on Profit_Margin
    pm_train = X_train["Profit_Margin"].to_numpy()
    pm_med = float(np.median(pm_train))
    pm_mad = float(np.median(np.abs(pm_train - pm_med))) * 1.4826 or 1e-6

    best_z_thresh = 3.5
    best_z_f1 = -1.0
    val_z = np.abs(X_val["Profit_Margin"].to_numpy() - pm_med) / pm_mad
    for thresh in [3.0, 3.5, 4.0, 4.5, 5.0]:
        pred = (val_z > thresh).astype(int)
        f1 = f1_score(y_val, pred, zero_division=0)
        if f1 > best_z_f1:
            best_z_f1 = f1
            best_z_thresh = thresh
    val_stat_metrics = anomaly_metrics(
        y_val, (val_z > best_z_thresh).astype(int), val_z
    )

    pm_tv = X_train_val["Profit_Margin"].to_numpy()
    pm_tv_med = float(np.median(pm_tv))
    pm_tv_mad = float(np.median(np.abs(pm_tv - pm_tv_med))) * 1.4826 or 1e-6
    test_z = np.abs(X_test["Profit_Margin"].to_numpy() - pm_tv_med) / pm_tv_mad
    test_stat_metrics = anomaly_metrics(
        y_test, (test_z > best_z_thresh).astype(int), test_z
    )

    # 3. Candidate IsolationForest with domain consistency features (tuned on val ONLY)
    best_contam = 0.005
    best_val_f1 = -1.0
    val_domain_results = {}
    for contam in [0.004, 0.005, 0.006, 0.008, 0.01]:
        pipe = Pipeline(
            [
                ("domain", FunctionTransformer(add_domain_anomaly_features)),
                ("scale", StandardScaler()),
                (
                    "iso",
                    IsolationForest(
                        n_estimators=200, contamination=contam, random_state=42
                    ),
                ),
            ]
        )
        pipe.fit(X_train)
        pred_v = (pipe.predict(X_val) == -1).astype(int)
        score_v = -pipe.decision_function(X_val)
        m_v = anomaly_metrics(y_val, pred_v, score_v)
        val_domain_results[str(contam)] = m_v
        if m_v["f1"] > best_val_f1:
            best_val_f1 = m_v["f1"]
            best_contam = contam

    # Evaluate selected contamination on held-out test set
    best_pipe = Pipeline(
        [
            ("domain", FunctionTransformer(add_domain_anomaly_features)),
            ("scale", StandardScaler()),
            (
                "iso",
                IsolationForest(
                    n_estimators=200, contamination=best_contam, random_state=42
                ),
            ),
        ]
    )
    best_pipe.fit(X_train_val)
    test_dom_pred = (best_pipe.predict(X_test) == -1).astype(int)
    test_dom_score = -best_pipe.decision_function(X_test)

    return {
        "dataset_rows": len(df),
        "total_anomalies": int(y.sum()),
        "split_sizes": {
            "train": {"rows": len(X_train), "anomalies": int(y_train.sum())},
            "val": {"rows": len(X_val), "anomalies": int(y_val.sum())},
            "test": {"rows": len(X_test), "anomalies": int(y_test.sum())},
        },
        "validation_metrics": {
            "baseline_if_raw": anomaly_metrics(y_val, val_base_pred, val_base_score),
            f"robust_zscore_profit_margin (z>{best_z_thresh})": val_stat_metrics,
            "domain_if_tuning_by_contamination": val_domain_results,
            "selected_contamination": best_contam,
        },
        "held_out_test_metrics": {
            "baseline_if_raw": anomaly_metrics(y_test, test_base_pred, test_base_score),
            f"robust_zscore_profit_margin (z>{best_z_thresh})": test_stat_metrics,
            f"domain_if (contamination={best_contam})": anomaly_metrics(
                y_test, test_dom_pred, test_dom_score
            ),
        },
    }


def main():
    report = {
        "forecasting": evaluate_forecasting(),
        "segmentation": evaluate_segmentation(),
        "anomaly_detection": evaluate_anomaly_detection(),
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
