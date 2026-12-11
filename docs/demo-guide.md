# ANVAYA — 3–5 Minute Demo Guide

This guide walks through a complete end-to-end demonstration of ANVAYA using local sample data (`sample_sales.csv` or `backend/data/sample_business_data_v2.csv`).

---

## Pre-Demo Checklist (Local Development)

1. Start the backend from `backend/` with `.venv` active:
   ```powershell
   uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```
2. Start the frontend from `frontend/`:
   ```powershell
   npm run dev
   ```
3. Open `http://localhost:5173` (confirm the footer shows `API CONNECTED`).

---

## Walkthrough Script (3–5 Minutes)

### 1. Business Problem (0:00 – 0:30)
- **Talk track:** Small and mid-sized teams store sales and transaction data in spreadsheets, making it slow to spot revenue trends, customer value tiers, and billing anomalies—while pasting raw customer tables directly into AI chatbots exposes sensitive records and risks hallucinated math.

### 2. The ANVAYA Solution (0:30 – 0:50)
- **Talk track:** ANVAYA keeps all numerical modeling deterministic in Python (Pandas + Scikit-learn) and uses the Groq LLM solely to translate aggregated analytics into structured executive recommendations, protected by per-user JWT authentication and dataset ownership.

### 3. Sign Up & Log In (0:50 – 1:15)
- Navigate to `/signup` (or `/login`).
- Register a user (`POST /api/auth/signup`), showing client-side validation and redirect to `/workspace`.
- Point out the user's name and `Logout` button in the navbar and explain that `AuthContext` stores the JWT in `sessionStorage` and verifies it via `/api/auth/me`.

### 4. Upload Sample Business CSV (1:15 – 1:45)
- On **Data Workspace**, click **Choose CSV file** and upload `backend/data/sample_business_data_v2.csv` (or `sample_sales.csv` for quick preview).
- Highlight the 4 KPI cards (`Total records`, `Total columns`, `Missing values`, `Duplicate rows`), **Revenue by region** and **Revenue by category** Recharts bar charts, **Column overview**, **Dataset preview**, and **Saved datasets** list.

### 5. Data Cleaning & Profiling (1:45 – 2:10)
- Click **Run data cleaning** (`POST /api/clean`).
- Show the **Cleaning report** (`Rows removed`, `Duplicates removed`, `Missing before`, `Missing after`), explaining median numeric imputation and mode categorical imputation.

### 6. Analytics Dashboard: Forecasting, Segmentation & Anomalies (2:10 – 3:15)
- Click **Business Analytics** (`/analytics`); note that the active dataset selection carries over automatically.
- Walk through the three deterministic ML cards:
  1. **Sales Forecast:** 7-day projected revenue line chart (`RandomForestRegressor` on uploaded CSVs using strictly past lags; cached in `analysis_results` until **Regenerate insights ↻** is clicked).
  2. **Customer Segmentation:** `KMeans` segments selected by silhouette score, showing customer count and average profit per cluster.
  3. **Anomaly Detection:** `IsolationForest` flagged transactions table plus **Analysis History**.

### 7. AI Business Insights (3:15 – 3:50)
- Click **AI Insights** (`/ai-insights`) and click **Generate AI Insights**.
- Explain that `build_business_context()` strips raw transaction/customer identifiers before calling Groq, and `SafeMarkdown` safely renders the structured recommendations alongside **Previous AI Insights** history.

### 8. Reports Generation & Authenticated Download (3:50 – 4:25)
- Click **Reports** (`/reports`), click **Generate Report**, preview the consolidated Markdown report, and click **Download**.
- Mention that the download uses an authenticated Axios `blob` request (`Authorization: Bearer <token>`) rather than an unauthenticated `window.open()`.

### 9. Conclusion & Technical Decisions (4:25 – 4:50)
- Summarize key engineering highlights: strict dataset ownership isolation (`401`/`404`), leakage-free ML evaluation (`evaluate_models.py`), route code-splitting (`-64%` initial JS bundle), `run_qa.py` automated QA (53 backend + 13 Playwright tests), Docker Compose, and GitHub Actions CI.

---

## Presentation Screenshot Inventory (`docs/demo-screenshots/`)

| Screenshot | Screen / Purpose |
|---|---|
| `docs/demo-screenshots/01-login.png` | Sign-in screen (`/login`) showing ANVAYA design system and footer `API CONNECTED` indicator |
| `docs/demo-screenshots/02-signup.png` | Account registration screen (`/signup`) |
| `docs/demo-screenshots/03-workspace.png` | Data Workspace (`/workspace`) with uploaded CSV KPIs, Region/Category charts, cleaning report, and Saved Datasets |
| `docs/demo-screenshots/04-analytics.png` | Business Analytics (`/analytics`) showing 7-day forecast chart, customer segmentation, and anomaly detection |
| `docs/demo-screenshots/05-ai-insights.png` | AI Business Insights (`/ai-insights`) with Markdown recommendations and saved insight history |
| `docs/demo-screenshots/06-reports.png` | Business Reports (`/reports`) with report archive, Markdown preview, and authenticated download button |
