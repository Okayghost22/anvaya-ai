# ANVAYA — Database & Machine Learning Documentation

---

## Part 1: Database Design (`backend/app/models/`)

ANVAYA uses SQLAlchemy ORM configured in [database.py](file:///d:/anvaya-ai/backend/app/database.py) (`DATABASE_URL` pointing to Neon PostgreSQL in runtime, or SQLite in isolated QA).

### 1.1 Schema & Models

| Table (`__tablename__`) | Columns | Constraints & Indexes |
|---|---|---|
| `users` (`User`) | `id` (PK), `name` (`String(100)`), `email` (`String(255)`), `password_hash` (`String(255)`), `created_at` (`DateTime`) | `id` PK indexed; `email` `unique=True, index=True` |
| `datasets` (`Dataset`) | `id` (PK), `user_id` (FK → `users.id`), `filename` (`String(255)`), `file_path` (`String(500)`), `row_count` (`Integer`), `column_count` (`Integer`), `status` (`String(50)`), `created_at` (`DateTime`) | `id` PK indexed; `user_id` `index=True`, `nullable=True` (preserves legacy `NULL` datasets without leaking them to users) |
| `analysis_results` (`AnalysisResult`) | `id` (PK), `dataset_id` (FK → `datasets.id`), `analysis_type` (`String(100)`), `results` (`JSON`), `created_at` (`DateTime`) | `id` PK indexed; `dataset_id` `index=True, nullable=False` |
| `reports` (`Report`) | `id` (PK), `dataset_id` (FK → `datasets.id`), `title` (`String(255)`), `content` (`Text`), `created_at` (`DateTime`) | `id` PK indexed; `dataset_id` `index=True, nullable=False` |

### 1.2 Ownership & Authorization Model
- Every newly uploaded dataset stores `Dataset.user_id = current_user.id`.
- `get_owned_dataset_or_404(db, dataset_id, current_user)` ([authorization.py](file:///d:/anvaya-ai/backend/app/services/authorization.py)) filters by both `Dataset.id == dataset_id` and `Dataset.user_id == current_user.id`.
- `AnalysisResult` and `Report` inherit ownership strictly through their parent `dataset_id`.
- Legacy datasets with `user_id IS NULL` are never reassigned on signup and never match `Dataset.user_id == current_user.id`.
- Deleting a dataset deletes dependent `Report` and `AnalysisResult` rows first, deletes the `Dataset` record, and unlinks the CSV file inside `UPLOAD_DIR`.

---

## Part 2: Machine Learning Pipeline & Measured Evaluation

Authoritative source of measured numbers: [ml_evaluation_report.md](file:///d:/anvaya-ai/backend/reports/ml_evaluation_report.md), produced by [evaluate_models.py](file:///d:/anvaya-ai/backend/evaluate_models.py) and [train_models.py](file:///d:/anvaya-ai/backend/train_models.py) with fixed `random_state=42`.

### 2.1 Sales Forecasting (`sales_forecast.pkl`)
- **Dataset:** `daily_sales.csv` (`731` days, `717` usable after 14-day lag warmup; `2024-01-15` to `2025-12-31`).
- **Input Features (9 schema columns):** `Day`, `Month`, `DayOfWeek`, `DayOfYear`, `TimeIndex`, `Revenue_Lag_1`, `Revenue_Lag_7`, `Revenue_Lag_14`, `Rolling_Mean_7` (strictly past values via `.shift(1)`). Pipeline derives cyclical sin/cos encodings and weekend/Q4 indicators in [ml_features.py](file:///d:/anvaya-ai/backend/app/services/ml_features.py).
- **Split:** Chronological `60 / 20 / 20` (`430` train / `143` val / `144` held-out test from `2025-08-10`).
- **80/20 Held-Out Test Results:**
  - Naive (`Lag_1`): MAE `926,534.72`, RMSE `1,172,594.73`, R² `-0.9497`, sMAPE `55.05%`
  - Seasonal Naive (`Lag_7`): MAE `921,952.58`, RMSE `1,168,637.09`, R² `-0.9365`, sMAPE `55.40%`
  - Moving Average (`7d`): MAE `694,638.03`, RMSE `854,009.54`, R² `-0.0342`, sMAPE `42.89%`
  - `RandomForestRegressor` (Baseline): MAE `645,907.60`, RMSE `803,472.17`, R² `0.0846`, sMAPE `40.11%` (recursive 7-day R² `0.0732`)
  - `HistGradientBoostingRegressor` (Baseline): MAE `712,187.77`, RMSE `887,662.41`, R² `-0.1173`, sMAPE `45.60%`
  - **`Ridge(alpha=50)` Trend+Seasonality (Selected):** MAE **`628,798.35`**, RMSE **`774,647.01`**, R² **`0.1491`**, sMAPE **`39.24%`** (recursive 7-day MAE **`624,213.25`**, R² **`0.1544`**)

### 2.2 Customer Segmentation (`customer_segmentation.pkl` + `customer_scaler.pkl`)
- **Dataset:** `customer_features.csv` (`150` customers).
- **Approach:** Compared 7-feature baseline vs RFM vs Core Value 3 features (`Total_Revenue`, `Total_Orders`, `Average_Order_Value`) with `StandardScaler` and `PowerTransformer` across `k = 2..6`.
- **Results:**
  - Baseline (7 features, `k = 2`): Silhouette `0.2561`, Davies-Bouldin `1.4409`, Calinski-Harabasz `62.18`, sizes `{0: 87, 1: 63}`.
  - **Selected Core Value 3 features (`k = 2`):** Silhouette **`0.3787`**, Davies-Bouldin **`1.0108`**, Calinski-Harabasz **`114.02`**, sizes `{0: 91 (Standard Buyers), 1: 59 (High-Value Buyers)}`.

### 2.3 Anomaly Detection (`anomaly_detection.pkl`)
- **Dataset:** `anomaly_features.csv` (`10,000` transactions: `9,950` normal, `50` anomalies).
- **Leakage Prevention:** `Transaction_ID` and `Anomaly_Truth` are strictly excluded from all model inputs and transforms.
- **Split:** Stratified `60 / 20 / 20` (`6,000` train / `2,000` val / `2,000` held-out test with `10` anomalies). Tuning (`contamination=0.005`, Robust Z-score `z > 3.0`) ran on validation only.
- **Pipeline Features:** `Profit_Margin`, `Implied_Price_Ratio = Revenue / (Units_Sold * Unit_Price * (1 - Discount / 100))`, `Cost_to_Revenue_Ratio`, `log1p(Revenue)`, `log1p(Cost)` + `StandardScaler` + `IsolationForest(n_estimators=200, contamination=0.005)`.
- **Held-Out Test Results (`2,000` rows):**
  - Baseline `IsolationForest` (raw 7 features): Precision `0.4444`, Recall `0.4000`, F1 `0.4211`, ROC-AUC `0.9810`, PR-AUC `0.4867`, CM `[[1985, 5], [6, 4]]`
  - Robust Z-Score (`Profit_Margin`, `z > 3.0`): Precision `1.0000`, Recall `1.0000`, F1 `1.0000`, ROC-AUC `1.0000`, PR-AUC `1.0000`, CM `[[1990, 0], [0, 10]]`
  - **Domain `IsolationForest` (`c=0.005`, Selected):** Precision **`1.0000`**, Recall **`1.0000`**, F1 **`1.0000`**, ROC-AUC **`1.0000`**, PR-AUC **`1.0000`**, CM **`[[1990, 0], [0, 10]]`**

### 2.4 Generalization Risks & Limitations
- **Synthetic V2 Separability:** V2 injects `5×` revenue spikes with unchanged cost, creating a disjoint `0.4006` gap in `Profit_Margin` (`[0.25, 0.45]` vs `[0.8506, 0.8888]`). Sensitivity testing on overlapping `1.35×` spikes reduced `Domain_IF` F1 to `0.444` (and `0.522` on mixed margin-preserving anomalies).
- **Daily Revenue Noise:** Stochastic product mix (`₹900` Mouse vs `₹585,000` 9-Laptop orders) limits daily R² (`0.1491`).
- **Uploaded User CSVs (`dataset_analytics.py`):** Per-user uploaded datasets train lightweight models on the fly rather than using the static V2 `.pkl` artifacts because column schemas vary per upload.
