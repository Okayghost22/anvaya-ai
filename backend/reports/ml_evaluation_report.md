# ANVAYA — ML Evaluation & Model Improvement Report (Phase 5.2)

**Evaluation Script:** `backend/evaluate_models.py`  
**Training Script:** `backend/train_models.py`  
**Shared Inference Feature Transforms:** `backend/app/services/ml_features.py`  
**Fixed Random Seed:** `42`  

---

## 1. Dataset Description

All offline model evaluations were performed on the V2 synthetic business dataset (`backend/data/sample_business_data_v2.csv`, 10,000 transactions from `2024-01-01` to `2025-12-31`, 150 customers, 8 products across 3 categories and 4 regions) and its preprocessed tables in `backend/data/processed/`:

| Processed Table | Rows | Columns | Purpose |
|---|---:|---:|---|
| `daily_sales.csv` | 731 | 5 | Daily aggregated revenue, units sold, transaction count, average discount (`2024-01-01` to `2025-12-31`) |
| `customer_features.csv` | 150 | 8 | Per-customer RFM and value aggregates (`Total_Revenue`, `Total_Orders`, `Total_Units`, `Average_Order_Value`, `Total_Profit`, `Average_Discount`, `Recency`) |
| `anomaly_features.csv` | 10,000 | 9 | Transaction-level numeric and ratio features plus `Anomaly_Truth` (`9,950` normal, `50` anomalies — `0.50%` positive rate) |

---

## 2. Target Definitions

1. **Sales Forecasting:** Next-day total `Revenue` (`daily_sales.csv`), evaluated both on single-step predictions and 7-day recursive rollout matching `app/services/prediction_service.py::forecast_sales`.
2. **Customer Segmentation:** Unsupervised cluster assignment (`Segment`) over aggregated customer behavior profiles (`customer_features.csv`).
3. **Anomaly Detection:** Binary transaction anomaly indicator (`Anomaly_Truth`: `1` = injected anomalous revenue event, `0` = normal transaction) evaluated against unsupervised outlier predictions (`-1` mapped to `1`, `1` mapped to `0`).

---

## 3. Feature Descriptions

### Forecasting (9 Inference Schema Columns)
- Calendar & trend: `Day`, `Month`, `DayOfWeek`, `DayOfYear`, `TimeIndex`
- Strictly historical lags (computed using `shift` prior to the forecast target): `Revenue_Lag_1`, `Revenue_Lag_7`, `Revenue_Lag_14`, `Rolling_Mean_7`
- **Pipeline-derived features (in `build_forecast_feature_matrix`):** `TimeIndex`, `is_weekend`, `is_q4`, `sin(2π·DayOfYear/365.25)`, `cos(2π·DayOfYear/365.25)`, `sin(2π·DayOfWeek/7)`, `cos(2π·DayOfWeek/7)`, plus the 4 lag/rolling features.

### Customer Segmentation
- **Baseline (7 features):** `Total_Revenue`, `Total_Orders`, `Total_Units`, `Average_Order_Value`, `Total_Profit`, `Average_Discount`, `Recency`.
- **Selected Core Value Features (3 features):** `Total_Revenue`, `Total_Orders`, `Average_Order_Value` (excludes noisy uniform `Average_Discount`/`Recency` and redundant collinear `Total_Units`/`Total_Profit`).

### Anomaly Detection (7 Raw Schema Columns, Leakage-Free)
- **Raw schema columns:** `Revenue`, `Units_Sold`, `Unit_Price`, `Discount`, `Cost`, `Profit`, `Profit_Margin`.
- **Excluded leakage/identifier columns:** `Transaction_ID`, `Customer_ID`, row index, and `Anomaly_Truth`.
- **Pipeline-derived domain consistency features (in `add_domain_anomaly_features`):** `Profit_Margin`, `Implied_Price_Ratio = Revenue / (Units_Sold × Unit_Price × (1 − Discount / 100))`, `Cost_to_Revenue_Ratio = Cost / Revenue`, `log1p(Revenue)`, `log1p(Cost)`.

---

## 4. Train / Validation / Test Split Methodology

- **Forecasting:** Strictly chronological splitting after dropping the initial 14-day lag warmup (`717` usable rows, `2024-01-15` to `2025-12-31`):
  - **Train (60%):** `430` days (`2024-01-15` to `2025-03-19`)
  - **Validation (20%):** `143` days (`2025-03-20` to `2025-08-09`)
  - **Held-out Test (20%, matching baseline 80/20 split starting `2025-08-10`):** `144` days (`2025-08-10` to `2025-12-31`)
- **Customer Segmentation:** Unsupervised clustering on all `150` customer summaries across `k = 2..6`.
- **Anomaly Detection:** Stratified 60 / 20 / 20 split (`random_state=42`, stratified by `Anomaly_Truth`):
  - **Train:** `6,000` rows (`30` anomalies)
  - **Validation (hyperparameter/contamination tuning only):** `2,000` rows (`10` anomalies)
  - **Held-out Test (untouched during tuning):** `2,000` rows (`10` anomalies, `1,990` normal)

---

## 5. Data Leakage Prevention

- **Forecasting:** Never uses random train/test splitting. `Rolling_Mean_7` uses `.shift(1).rolling(7).mean()` so same-day target values never enter features; recursive 7-day rollout feeds only model predictions forward.
- **Anomaly Detection:** `Anomaly_Truth` and `Transaction_ID` are dropped before feature extraction (`X_anomaly`). Contamination and Z-score thresholds were tuned exclusively on the 2,000-row validation split; the 2,000-row test split was evaluated once after locking choices.
- **Persistence:** Feature engineering functions live in `backend/app/services/ml_features.py` inside scikit-learn `Pipeline` objects so training and `prediction_service.py` execute identical transformations with preserved `feature_names_in_`.

---

## 6. Baseline vs New Metrics — Forecasting

### Historical & Chronological Single-Step Comparison (80/20 Test Split: `144` days, `2025-08-10` – `2025-12-31`)

| Model | MAE | RMSE | R² | MAPE (%) | sMAPE (%) | Source |
|---|---:|---:|---:|---:|---:|---|
| Naive (`Lag_1`) | 926,534.72 | 1,172,594.73 | -0.9497 | 71.04 | 55.05 | Newly measured |
| Seasonal Naive (`Lag_7`) | 921,952.58 | 1,168,637.09 | -0.9365 | 69.48 | 55.40 | Newly measured |
| Moving Average (`7d`) | 694,638.03 | 854,009.54 | -0.0342 | 56.72 | 42.89 | Newly measured |
| Random Forest (Baseline) | 645,907.60 | 803,472.17 | 0.0846 | 54.11 | 40.11 | Historical & verified |
| HistGradientBoosting (Baseline) | 712,187.77 | 887,662.41 | -0.1173 | 56.59 | 45.60 | Historical & verified |
| Huber Trend+Seasonality | 710,773.97 | 937,158.04 | -0.2453 | 47.60 | 44.56 | Newly measured |
| Ridge Trend+Seasonality (`alpha=10`) | 630,983.69 | 777,059.20 | 0.1438 | 56.94 | 39.37 | Newly measured |
| **Ridge Trend+Seasonality (`alpha=50`, Selected)** | **628,798.35** | **774,647.01** | **0.1491** | 56.29 | **39.24** | **Newly measured** |

### Validation Split (`20%`, `143` days) & Multi-Step 7-Day Recursive Test Comparison

| Model | Val MAE | Val RMSE | Val R² | Recursive 7d Test MAE | Recursive 7d Test RMSE | Recursive 7d Test R² |
|---|---:|---:|---:|---:|---:|---:|
| Seasonal Naive (`Lag_7`) | 686,314.72 | 883,413.49 | -0.7041 | 908,235.09 | 1,158,918.70 | -0.9118 |
| Random Forest (Baseline) | 504,585.50 | 648,022.02 | 0.0830 | 650,736.71 | 806,911.90 | 0.0732 |
| **Ridge Trend+Seasonality (`alpha=50`)** | 506,093.70 | 649,257.02 | 0.0795 | **624,213.25** | **770,771.58** | **0.1544** |

**Forecasting Finding:** Tree models (`RandomForestRegressor`, `HistGradientBoostingRegressor`) cannot extrapolate the linear growth trend (`+0.05%/day`) beyond the training window's `TimeIndex` and revenue ceiling, which degraded Q4 2025 predictions. Adding cyclical calendar encodings, Q4/weekend indicators, and `Ridge(alpha=50)` extrapolation reduced test MAE by `17,109.25`, test RMSE by `28,825.16`, and raised R² from `0.0846` to `0.1491` (and recursive 7-day R² from `0.0732` to `0.1544`). Note that daily R² remains modest (`~0.15`) because each day averages only `~13.7` transactions across products ranging from `₹900` (Mouse) to `₹585,000` (9 Laptops), creating high irreducible daily mix variance.

---

## 7. Cluster Evaluation — Customer Segmentation

| Configuration | Best `k` | Silhouette (↑) | Davies-Bouldin (↓) | Calinski-Harabasz (↑) | Cluster Sizes |
|---|---:|---:|---:|---:|---|
| Baseline (7 features, `StandardScaler`) | 2 | 0.2561 | 1.4409 | 62.18 | `{0: 87, 1: 63}` |
| Baseline (7 features, `PowerTransformer+StandardScaler`) | 2 | 0.2500 | 1.4294 | 65.13 | `{0: 72, 1: 78}` |
| RFM 4 features (`Total_Revenue`, `Total_Orders`, `AOV`, `Recency`) | 3 | 0.3013 | 1.1468 | 62.29 | `{0: 75, 1: 52, 2: 23}` |
| Core Value 3 features (`PowerTransformer+StandardScaler`) | 2 | 0.3652 | 1.0188 | 112.91 | `{0: 74, 1: 76}` |
| **Core Value 3 features (`StandardScaler`, Selected)** | **2** | **0.3787** | **1.0108** | **114.02** | `{0: 91, 1: 59}` |

Full `k = 2..6` sweep for the selected **Core Value 3 features (`Total_Revenue`, `Total_Orders`, `Average_Order_Value`)**:

| `k` | Silhouette | Davies-Bouldin | Calinski-Harabasz | Cluster Sizes |
|---:|---:|---:|---:|---|
| 2 | **0.3787** | 1.0108 | **114.02** | `{0: 91, 1: 59}` |
| 3 | 0.3285 | 1.0278 | 100.46 | `{0: 65, 1: 51, 2: 34}` |
| 4 | 0.3312 | 0.9190 | 104.29 | `{0: 48, 1: 34, 2: 29, 3: 39}` |
| 5 | 0.3396 | 0.8990 | 104.65 | `{0: 37, 1: 21, 2: 18, 3: 45, 4: 29}` |
| 6 | 0.3563 | 0.8493 | 108.94 | `{0: 25, 1: 40, 2: 20, 3: 18, 4: 14, 5: 33}` |

### Business Profiles for Selected `k = 2` Clusters (`customer_features.csv`)

| Segment | Customers | Mean Total Revenue | Mean Orders | Mean AOV | Mean Profit | Mean Recency (days) | Evidence-Based Description |
|---|---:|---:|---:|---:|---:|---:|---|
| Segment 0 | 91 | 5,875,992.22 | 64.56 | 91,476.38 | 2,096,802.41 | 11.80 | **Standard Buyers:** Lower average order value and lower cumulative spend |
| Segment 1 | 59 | 8,401,326.97 | 69.92 | 120,998.50 | 3,099,689.56 | 9.81 | **High-Value Buyers:** `+43.0%` higher total revenue, `+32.3%` higher AOV, and slightly higher order frequency |

**Limitation:** Because customers in `generate_dataset_v2.py` were sampled uniformly at random without distinct latent personas, even the improved silhouette (`0.3787`) reflects continuous spend separation along a unimodal distribution rather than sharply separated behavioral archetypes.

---

## 8. Anomaly Detection Evaluation & Confusion Matrices

### Note on Historical Baseline vs Leakage-Free Evaluation
- **Historical baseline (`train_models.py` in-sample across all 10,000 rows):** Precision `0.3200`, Recall `0.3200`, F1 `0.3200`, Confusion Matrix `[[9916, 34], [34, 16]]` (`34` false positives, `34` false negatives).
- **Why raw features failed:** `Revenue` spans three orders of magnitude across products (`Mouse` vs `Laptop`), so legitimate multi-unit Laptop orders appeared more extreme in raw Euclidean/split space than `5×` inflated Mouse/Keyboard anomalies, causing `34` false positives and `34` false negatives.

### Validation Split (`2,000` rows, `10` anomalies) — Tuning Only

| Model | Precision | Recall | F1 | ROC-AUC | PR-AUC | Confusion Matrix `[[TN, FP], [FN, TP]]` |
|---|---:|---:|---:|---:|---:|---|
| Baseline `IsolationForest` (raw 7 features, `c=0.005`) | 0.4545 | 0.5000 | 0.4762 | 0.9765 | 0.4573 | `[[1984, 6], [5, 5]]` |
| Statistical Baseline (Robust Z-score on `Profit_Margin`, `z > 3.0`) | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | `[[1990, 0], [0, 10]]` |
| Domain `IsolationForest` (`c=0.004`) | 1.0000 | 0.7000 | 0.8235 | 1.0000 | 1.0000 | `[[1990, 0], [3, 7]]` |
| **Domain `IsolationForest` (`c=0.005`, Selected)** | **1.0000** | **1.0000** | **1.0000** | **1.0000** | **1.0000** | `[[1990, 0], [0, 10]]` |
| Domain `IsolationForest` (`c=0.006`) | 0.9091 | 1.0000 | 0.9524 | 1.0000 | 1.0000 | `[[1989, 1], [0, 10]]` |

### Held-Out Test Split (`2,000` rows, `10` anomalies, untouched during tuning)

| Model | Precision | Recall | F1 | ROC-AUC | PR-AUC | Confusion Matrix `[[TN, FP], [FN, TP]]` |
|---|---:|---:|---:|---:|---:|---|
| Baseline `IsolationForest` (raw 7 features, `c=0.005`) | 0.4444 | 0.4000 | 0.4211 | 0.9810 | 0.4867 | `[[1985, 5], [6, 4]]` |
| Statistical Baseline (Robust Z-score on `Profit_Margin`, `z > 3.0`) | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | `[[1990, 0], [0, 10]]` |
| **Domain `IsolationForest` (`c=0.005`, Selected)** | **1.0000** | **1.0000** | **1.0000** | **1.0000** | **1.0000** | `[[1990, 0], [0, 10]]` |

---

## 9. Artifacts Updated & Backups Created

Baseline artifacts were backed up before replacement to `backend/models/backups/`:
- `backend/models/backups/sales_forecast.pkl` (`6,413,313` bytes)
- `backend/models/backups/customer_segmentation.pkl` (`1,439` bytes)
- `backend/models/backups/customer_scaler.pkl` (`1,135` bytes)
- `backend/models/backups/anomaly_detection.pkl` (`1,484,793` bytes)

Updated validated artifacts in `backend/models/` (verified compatible with `app/services/prediction_service.py`):
- `backend/models/sales_forecast.pkl` (`Ridge Trend+Seasonality` Pipeline)
- `backend/models/customer_segmentation.pkl` + `backend/models/customer_scaler.pkl` (`Core Value 3 features`, `k=2`)
- `backend/models/anomaly_detection.pkl` (`Domain Consistency + StandardScaler + IsolationForest` Pipeline)

---

## 10. Limitations

1. **Synthetic Dataset Assumptions:** The V2 dataset injects `5×` revenue spikes without changing cost (`Profit_Margin` shifts from `0.25–0.45` to `0.85–0.89`), making anomalies cleanly separable once domain ratios are computed. Real-world fraud or operational anomalies (e.g., unit-price manipulation or subtle cost inflation) may exhibit lower separability and require threshold recalibration.
2. **Daily Forecast Variance:** Daily revenue depends heavily on stochastic transaction counts and product mix (`R² = 0.1491`). Weekly aggregation or product-level forecasting reduces variance substantially compared to daily totals.
3. **Uniform Customer Sampling:** Synthetic customer records lack distinct behavioral cohorts, limiting silhouette ceiling (`0.3787`).
4. **Uploaded Dataset ML (`dataset_analytics.py`):** Per-user uploaded CSVs use on-the-fly Random Forest / K-Means / Isolation Forest in `dataset_analytics.py` because column schemas vary by user upload; these were left intact to preserve existing upload flexibility.

---

## 11. Recommended Next Steps

1. When real historical business data replaces `sample_business_data_v2.csv`, re-run `evaluate_models.py` using rolling-origin cross-validation for forecasting and re-tune anomaly `contamination` on labeled validation incidents.
2. Consider adding optional weekly forecast aggregation in the dashboard for lower-variance executive planning.
3. Monitor prediction residuals and anomaly flag rates over time to detect distribution drift before deploying to production workloads.
