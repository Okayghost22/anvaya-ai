# ANVAYA — AI-Powered Business Intelligence and Decision Platform

ANVAYA is a full-stack Business Intelligence (BI) and decision-support platform that combines deterministic data processing and machine learning with LLM-generated executive explanations. Users register and sign in securely, upload CSV datasets, inspect and clean data quality issues, run forecasting, customer segmentation, and anomaly detection, generate Groq-powered business insights, and export structured Markdown reports.

---

## 1. Problem Statement

Small and mid-sized business teams often maintain transactional sales exports in CSV files without dedicated data engineering or analytics teams. Raw spreadsheets fail to highlight upcoming revenue trends, distinct customer value segments, or unusual transactions, while generic AI chat tools lack deterministic numerical grounding and expose raw customer records when entire tables are pasted into prompts.

---

## 2. Solution & Key Capabilities

ANVAYA separates **deterministic numerical computation (Python + Scikit-learn)** from **natural-language decision synthesis (Groq LLM)**:

- **Authenticated Multi-User Workspace:** JWT authentication (`PyJWT`), Argon2 password hashing (`pwdlib`), protected React routes, and strict per-user dataset/report ownership.
- **CSV Ingestion & Data Quality:** Validated CSV upload (10 MB cap, filename sanitization, null-byte rejection), automated profiling (missing values, duplicates, numerical summary, region/category revenue breakdowns), and one-click statistical imputation & deduplication (`/api/clean`).
- **Deterministic Business Analytics:**
  - **Sales Forecasting:** Chronological lag-based regression (`RandomForestRegressor` for uploaded datasets; validated `Ridge` Trend+Seasonality pipeline for baseline static analytics).
  - **Customer Segmentation:** `KMeans` clustering with silhouette-guided cluster count selection.
  - **Anomaly Detection:** `IsolationForest` outlier detection over transaction features.
  - **Result Caching & History:** Computed dataset analyses are cached in PostgreSQL/SQLite (`analysis_results`) and browsable per dataset.
- **Evidence-Grounded AI Insights:** Summarizes cached analytics (explicitly stripping customer/transaction identifiers via `build_business_context`) and sends only aggregated statistics to Groq to generate structured Markdown recommendations.
- **Business Intelligence Reports:** Consolidates analytics and AI insights into downloadable `.md` reports via authenticated blob streaming.

---

## 3. Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 19, Vite 8, React Router 7, Axios, Recharts, Lucide React, React Markdown, oxlint |
| **Backend** | Python 3.9, FastAPI, Uvicorn, SQLAlchemy 2, Pydantic, Pandas, NumPy, Scikit-learn, Joblib |
| **Database** | Neon PostgreSQL (`psycopg` v3) in runtime; isolated SQLite for automated QA |
| **Generative AI** | Groq Python SDK (`groq`), configured via `GROQ_API_KEY` and `GROQ_MODEL` |
| **QA & Automation** | Pytest, FastAPI `TestClient` / HTTPX, Playwright (Chromium), custom `run_qa.py` runner |
| **Containers & CI** | Docker, Nginx (SPA + `/api/` proxy), Docker Compose, GitHub Actions |

---

## 4. Application Architecture

```text
React + Vite SPA (Protected Routes, Centralized Axios, SafeMarkdown, Lazy Chunks)
        │  HTTPS / JSON + Bearer JWT
        ▼
FastAPI API (Security Headers, Request-ID Logging, CORS, Auth & Ownership Guards)
   ├── /api/auth/*        ──► Argon2 + JWT (PyJWT)
   ├── /api/upload,/clean ──► Sanitized CSV Storage (UPLOAD_DIR) + Pandas Profiling
   ├── /api/analytics/*   ──► Scikit-learn ML (dataset_analytics & prediction_service)
   ├── /api/ai/*          ──► PII-stripped Context Builder ──► Groq Chat Completions
   └── /api/reports/*     ──► Markdown Report Builder & Authenticated Blob Download
        │
        ▼
SQLAlchemy ORM ──► Neon PostgreSQL (or SQLite in local/CI QA)
```

See [docs/architecture.md](docs/architecture.md) for the full Mermaid diagram and flow descriptions.

---

## 5. Data Processing Pipeline

1. **Ingestion (`POST /api/upload`):** Sanitizes the uploaded filename, enforces a 10 MB limit, rejects binary null bytes and malformed encodings, parses with Pandas, computes summary statistics and group aggregations, saves `dataset_<id>.csv` inside `UPLOAD_DIR`, and persists metadata under `current_user.id`.
2. **Cleaning (`POST /api/clean`):** Deduplicates rows, imputes numeric nulls with column medians, imputes categorical/object nulls with column modes (`"Unknown"` fallback), and returns before/after metrics and a 10-row preview.
3. **Offline V2 Benchmark Pipeline (`backend/prepare_data.py`):** Produces `daily_sales.csv` (731 days), `customer_features.csv` (150 customers), `clean_transactions.csv` (10,000 transactions), and `anomaly_features.csv` from `sample_business_data_v2.csv`.

---

## 6. Machine Learning Methodology

Detailed experiments, confusion matrices, and leakage checks are documented in [backend/reports/ml_evaluation_report.md](backend/reports/ml_evaluation_report.md) and [docs/database-and-ml.md](docs/database-and-ml.md).

- **Sales Forecasting:**
  - *Uploaded datasets (`dataset_analytics.py`):* Trains an on-the-fly `RandomForestRegressor` (150 trees) using calendar features and strictly past lags (`1`, `7`, `14` days, 7-day rolling mean), requiring at least 30 days of history.
  - *Static V2 benchmark (`sales_forecast.pkl`):* Evaluated chronologically (60/20/20 and 80/20 splits) against Naive (`Lag_1`), Seasonal Naive (`Lag_7`), Moving Average (`7d`), `RandomForestRegressor`, and `HistGradientBoostingRegressor`. Tree models failed to extrapolate the linear growth trend beyond the training range; a `Ridge(alpha=50)` Trend+Seasonality `Pipeline` improved 80/20 test R² from `0.0846` to `0.1491` (MAE `628,798.35`, RMSE `774,647.01`; 7-day recursive R² `0.1544`).
- **Customer Segmentation:**
  - *Uploaded datasets:* Aggregates per-customer revenue, orders, profit, and units, scales with `StandardScaler`, and selects `k ∈ [2, 5]` via silhouette score.
  - *Static V2 benchmark (`customer_segmentation.pkl` + `customer_scaler.pkl`):* Evaluated `k = 2..6` across Silhouette, Davies-Bouldin, and Calinski-Harabasz scores. Selecting Core Value features (`Total_Revenue`, `Total_Orders`, `Average_Order_Value`) improved Silhouette from `0.2561` to `0.3787` (`k = 2`).
- **Anomaly Detection:**
  - *Uploaded datasets:* Runs `IsolationForest` (`n_estimators=150`, adaptive contamination `1%–5%`) on scaled numeric columns (`>= 20` rows, `>= 2` numeric columns).
  - *Static V2 benchmark (`anomaly_detection.pkl`):* Evaluated on a stratified 60/20/20 split (`6,000` train / `2,000` val / `2,000` test) excluding `Transaction_ID` and `Anomaly_Truth`. Adding leakage-free domain consistency ratios (`Profit_Margin`, `Implied_Price_Ratio`, `Cost_to_Revenue_Ratio`, `log1p(Revenue)`, `log1p(Cost)`) in a `Pipeline` tuned on validation (`contamination=0.005`) improved held-out test metrics from `0.4211` F1 (`[[1985, 5], [6, 4]]`) to `1.0000` F1 (`[[1990, 0], [0, 10]]`) on V2's synthetic `5×` revenue spikes.

> **Important Realism Note:** Daily forecasting R² (`~0.15`) is modest due to high daily product-mix variance, and `1.0000` F1 on synthetic `5×` revenue anomalies reflects artificial class separation (`Profit_Margin` gap `0.45` vs `0.85`). Sensitivity testing on subtle `1.35×` spikes dropped `Domain_IF` F1 to `0.444`. Synthetic evaluation does **not** establish real-world production accuracy.

---

## 7. Generative AI Integration

`backend/app/services/ai_service.py` sends **only aggregated analytics** (never raw CSV rows, emails, customer IDs, or transaction IDs, enforced by `build_business_context()`) to the Groq Chat Completions API. The LLM generates structured Markdown sections (Executive Summary, Key Findings, Risk Assessment, Recommended Actions, Opportunities, Limitations) and never computes forecasts, clusters, or anomaly scores.

---

## 8. Authentication & Authorization

- Passwords are hashed using Argon2 (`pwdlib.PasswordHash.recommended()`).
- `POST /api/auth/signup` and `POST /api/auth/login` issue HS256 JWTs (`sub` + `exp` claims validated by `decode_access_token`).
- The frontend stores the JWT in `sessionStorage` (`frontend/src/api.js`), verifies sessions via `GET /api/auth/me`, and clears invalid/expired sessions on `401`.
- Every dataset, analytics, AI, and report endpoint enforces `get_owned_dataset_or_404(db, dataset_id, current_user)` (`401` if unauthenticated, `404` if missing or owned by another user, including legacy rows with `user_id = NULL`).

---

## 9. Database Design Overview

Four SQLAlchemy tables (`backend/app/models/`):
- `users`: `id`, `name`, `email` (unique indexed), `password_hash`, `created_at`
- `datasets`: `id`, `user_id` (FK -> `users.id`, indexed, nullable for legacy data), `filename`, `file_path`, `row_count`, `column_count`, `status`, `created_at`
- `analysis_results`: `id`, `dataset_id` (FK -> `datasets.id`, indexed), `analysis_type`, `results` (`JSON`), `created_at`
- `reports`: `id`, `dataset_id` (FK -> `datasets.id`, indexed), `title`, `content` (`Text`), `created_at`

---

## 10. API Overview

Full specification in [docs/api-reference.md](docs/api-reference.md) and interactive Swagger UI at `/docs` when running the backend:
- **Health:** `GET /`, `GET /api/health`, `GET /api/health/ready`
- **Auth:** `POST /api/auth/signup`, `POST /api/auth/login`, `GET /api/auth/me`
- **Datasets:** `POST /api/upload`, `POST /api/clean`, `GET /api/datasets`, `DELETE /api/datasets/{dataset_id}`
- **Analytics:** Public demo `/api/analytics/{forecast,segments,anomalies}`; Authenticated dataset `/api/analytics/datasets/{id}/{forecast,segments,anomalies,history}`
- **AI Insights:** `POST /api/ai/datasets/{id}/insights`, `GET /api/ai/datasets/{id}/history`
- **Reports:** `POST /api/reports/datasets/{id}`, `GET /api/reports/datasets/{id}`, `GET /api/reports/{report_id}`, `GET /api/reports/{report_id}/download`

---

## 11. Local Development Setup (Windows PowerShell)

### Prerequisites
- Python `3.9.x`
- Node.js `22.x` & `npm`

### Environment Variables
Copy the safe templates and fill in your local values (never commit `.env` files):

```powershell
Copy-Item backend\.env.example backend\.env
```

Required variables in `backend/.env`:
- `DATABASE_URL` — Neon PostgreSQL connection string (or `sqlite:///./local_dev.db` for offline dev)
- `JWT_SECRET_KEY` — Long random signing secret (32+ characters)
- `JWT_ALGORITHM` — `HS256` (default)
- `ACCESS_TOKEN_EXPIRE_MINUTES` — `60` (default)
- `GROQ_API_KEY` — Optional; required only for live AI insight generation
- `GROQ_MODEL` — `openai/gpt-oss-20b` (default)
- `ANVAYA_CORS_ORIGINS` — Optional comma-separated extra origins

### Backend Setup & Startup

```powershell
cd D:\anvaya-ai\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
python init_db.py
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### Frontend Setup & Startup

```powershell
cd D:\anvaya-ai\frontend
npm ci
npm run dev
```

Open `http://localhost:5173`.

---

## 12. Automated Testing & QA Commands

Run the entire isolated QA suite (compile check, 53 backend/DB/ML/security pytest checks against SQLite, frontend `oxlint`, production Vite build, and 13 Chromium Playwright E2E + live SQLite integration tests) from the project root:

```powershell
cd D:\anvaya-ai
.\backend\.venv\Scripts\python.exe run_qa.py
```

Generated reports are saved in `test-results/` (`qa-summary.json`, `qa-summary.html`, `backend-junit.xml`, `playwright-junit.xml`, `logs/`, `screenshots/`).

---

## 13. Docker Startup Instructions

Container definitions live in [backend/Dockerfile](backend/Dockerfile), [frontend/Dockerfile](frontend/Dockerfile), [frontend/nginx.conf](frontend/nginx.conf), and [docker-compose.yml](docker-compose.yml).

1. Copy `.env.example` to `.env` if customizing Neon or Groq (by default Compose starts safely with an isolated SQLite DB inside the `anvaya_uploads` volume).
2. Build and start both containers:

```powershell
docker compose up --build -d
```

3. Verify services:
   - Frontend (Nginx SPA + `/api/` reverse proxy): `http://localhost:5173`
   - Backend health: `http://localhost:8000/api/health`
4. Stop containers (keeping uploaded data volume):

```powershell
docker compose down
```

*(Note: Docker Engine is not installed on the current development host, so local container builds/runtime checks remain pending verification via Docker Desktop or GitHub Actions.)*

---

## 14. GitHub Actions CI

[.github/workflows/ci.yml](.github/workflows/ci.yml) runs on every `push` and `pull_request` to `main` across four jobs (`backend-tests`, `frontend-checks`, `playwright-e2e`, `docker-build`) using Python 3.9, Node 22, isolated SQLite, Chromium-only Playwright, dependency caching, and JUnit/screenshot artifact uploads—without requiring Neon credentials, Groq keys, or paid services.

---

## 15. Current Limitations

- **Synthetic Training Data:** Static models were trained on `sample_business_data_v2.csv`; daily forecasting R² is modest (`0.1491`), customer clusters show moderate separation (`silhouette = 0.3787`), and `1.0` anomaly F1 on `5×` synthetic spikes does not guarantee real-world fraud detection accuracy.
- **Synchronous Request Execution:** On-the-fly ML training for uploaded CSVs runs in-process rather than in an external task queue.
- **No Refresh-Token Rotation / Revocation Store:** Uses stateless short-lived JWTs (`60` minutes default) stored in `sessionStorage`.
- **Docker Local Verification Pending:** Dockerfiles and Compose configuration are written and YAML-validated, awaiting a host with Docker Engine installed.

---

## 16. Future Improvements

- Train forecasting, segmentation, and anomaly models on real historical business data with rolling-origin cross-validation and calibrated alerting thresholds.
- Add weekly/monthly forecast aggregation views and asynchronous background workers for large CSV uploads.
- Add refresh tokens, password reset flows, and role-based workspace sharing.
- Add automated schema migrations (Alembic) before multi-environment production deployments (Phase 5.5).

---

## Additional Documentation

- [System Architecture](docs/architecture.md)
- [API Reference](docs/api-reference.md)
- [Database & ML Documentation](docs/database-and-ml.md)
- [Demo Guide](docs/demo-guide.md)
- [Interview Preparation](docs/interview-preparation.md)
