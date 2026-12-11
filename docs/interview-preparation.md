# ANVAYA — Technical Interview Preparation

---

## 1. Elevator Pitches

### 60-Second Introduction
> ANVAYA is an AI-powered Business Intelligence platform built with React, FastAPI, PostgreSQL (Neon), Scikit-learn, and the Groq API. Instead of sending raw CSV files directly to an LLM—which risks exposing customer PII and producing unreliable math—ANVAYA separates deterministic data processing and machine learning from LLM explanation. Authenticated users upload CSV sales data, inspect and clean data quality issues, run sales forecasting, customer segmentation, and anomaly detection in Python, and then generate grounded Markdown business insights and downloadable reports. The project includes JWT authentication, per-user dataset ownership, isolated SQLite + Playwright QA automation (`run_qa.py`), and Docker/GitHub Actions CI.

### 3-Minute Technical Explanation
> ANVAYA follows a clean three-tier architecture: a React 19 + Vite frontend, a FastAPI backend, and a Neon PostgreSQL database managed via SQLAlchemy ORM.
>
> On the frontend, authentication is centralized in `AuthContext` and a single Axios client (`api.js`) that stores the JWT in `sessionStorage`, verifies active sessions via `/api/auth/me`, and intercepts `401` responses cleanly without redirect loops. Route-based `React.lazy()` code-splitting reduced the initial JS bundle by 64% (from 925.95 kB to 331.20 kB), and `SafeMarkdown` strips unsafe HTML and `javascript:` links from LLM and report outputs.
>
> On the backend, every user dataset is scoped to `Dataset.user_id` via `get_owned_dataset_or_404()`, preventing IDOR access across users (`401` unauthenticated, `404` unowned). Uploaded CSVs are validated for `.csv` extension, a 10 MB cap, binary null bytes, and safe storage paths inside `UPLOAD_DIR`.
>
> For analytics, uploaded datasets run deterministic Python pipelines (`RandomForestRegressor` for forecasting with strictly past lags, `KMeans` for customer segmentation, `IsolationForest` for anomaly detection), caching results in `analysis_results`. When the user requests AI insights, `build_business_context()` strips raw customer/transaction identifiers and sends only aggregated statistics to Groq. Finally, an automated QA runner (`run_qa.py`) executes compile checks, 53 isolated SQLite backend tests, `oxlint`, Vite build, and 13 Chromium Playwright E2E + live-server integration tests.

### 5-Minute Detailed Walkthrough
1. **Context & Problem (0:45):** Spreadsheet friction and why raw-data LLM prompts fail (hallucinated arithmetic + PII exposure).
2. **Security & Multi-Tenancy (1:00):** Argon2 (`pwdlib`), PyJWT (`sub` + `exp`), `sessionStorage` + `/api/auth/me`, `get_owned_dataset_or_404`, filename sanitization, path traversal protection, and authenticated blob downloads for reports.
3. **Data & ML Evaluation (1:30):** How `prepare_data.py`, `evaluate_models.py`, and `train_models.py` were audited—replacing non-extrapolating Random Forest with `Ridge(alpha=50)` Trend+Seasonality on daily V2 data (MAE `645,908` → `628,798`, R² `0.0846` → `0.1491`), pruning noisy features in K-Means (silhouette `0.2561` → `0.3787`), and preventing anomaly leakage while honestly explaining why synthetic `5×` spikes yield `1.0` F1 vs `0.444` F1 on subtle `1.35×` spikes.
4. **Performance & Hardening (0:45):** Frontend lazy chunks (`925.95 kB` → `331.20 kB`), `@lru_cache` on static CSV/anomaly inference (`0.2209s` → `<1ms` warm), DB foreign-key indexes, security headers, and `X-Request-ID` structured logging.
5. **QA, Docker & CI (1:00):** One-command `run_qa.py` with isolated SQLite + JUnit/JSON/HTML reporting, multi-stage Nginx frontend + non-root FastAPI Dockerfiles, and GitHub Actions CI.

---

## 2. Core Technical Q&A

1. **What is ANVAYA?**
   A full-stack AI-powered Business Intelligence platform that ingests business CSVs, cleans and profiles them, computes deterministic forecasts/segments/anomalies in Scikit-learn, and generates grounded executive Markdown insights and downloadable reports via Groq.

2. **Why did you build it?**
   To bridge the gap between raw spreadsheet exports and actionable business decisions without requiring a dedicated BI engineering stack, while practicing end-to-end production engineering (auth, security, ML evaluation, QA, and CI).

3. **What business problem does it solve?**
   It helps decision-makers move from raw transaction CSVs to cleaned data, forward revenue expectations, customer segments, flagged anomalies, and executive summaries in one workflow—without leaking raw customer records to external LLMs.

4. **Explain the architecture.**
   React 19 + Vite SPA communicating over REST JSON + Bearer JWT with FastAPI; FastAPI orchestrates SQLAlchemy ORM (Neon PostgreSQL / SQLite QA), Scikit-learn ML services, sanitized CSV disk storage, and the Groq SDK.

5. **Why FastAPI?**
   Automatic Pydantic request validation, clean `Depends()` dependency injection for DB sessions and `get_current_user` auth guards, async file upload streaming, native Python ML ecosystem compatibility, and built-in OpenAPI/Swagger docs.

6. **Why React?**
   Component reusability across the 4 workflow views, strong ecosystem (`react-router-dom`, `recharts`, `react-markdown`), and clean Vite build/code-splitting support (`React.lazy()`).

7. **Why PostgreSQL (Neon)?**
   Relational integrity between `users`, `datasets`, `analysis_results` (`JSON` column), and `reports` (`Text` column) with foreign-key constraints, indexed lookups, and serverless free-tier hosting via Neon.

8. **Why use Groq?**
   Fast inference on open-weight LLMs with a clean Python SDK and generous developer tier, making it practical for turning structured JSON analytics summaries into readable executive Markdown.

9. **Why separate ML computation from LLM explanation?**
   LLMs are probabilistic text generators, not numerical estimators. Computing forecasts, K-Means clusters, and Isolation Forest scores in Python ensures reproducibility and mathematical accuracy, while `build_business_context()` removes PII/raw rows before calling Groq.

10. **How does CSV ingestion work?**
    Frontend validates `.csv`, non-empty, and `<= 10 MB`. Backend sanitizes the filename, enforces `MAX_UPLOAD_BYTES` (`10 MB`), rejects `\x00` bytes and invalid encodings, profiles the DataFrame in Pandas, saves `dataset_<id>.csv` verified inside `UPLOAD_DIR`, and commits metadata to `datasets` with rollback + file cleanup on error.

11. **How does data cleaning work?**
    `POST /api/clean` removes exact duplicate rows, imputes missing numeric values with the column median, and imputes missing object/category values with the column mode (falling back to `"Unknown"`), returning before/after quality metrics and a preview.

12. **Explain the forecasting model and evaluation.**
    On the static V2 daily revenue benchmark (`731` days, chronological `60/20/20` and `80/20` splits, strictly past lags), tree models (`RandomForestRegressor` R² `0.0846`, `HistGradientBoosting` R² `-0.1173`) failed to extrapolate the upward trend past the training max. A `Ridge(alpha=50)` Trend+Seasonality `Pipeline` improved held-out test MAE to `628,798.35` and R² to `0.1491` (`0.1544` recursive 7-day R²). Daily R² remains modest because random daily product mix creates high variance.

13. **Explain customer segmentation and silhouette score.**
    Silhouette measures cluster cohesion vs separation in `[-1, 1]`. Pruning noisy uniform columns (`Average_Discount`, `Recency`) and redundant collinear columns (`Total_Units`, `Total_Profit`) down to `Total_Revenue`, `Total_Orders`, and `Average_Order_Value` improved V2 K-Means silhouette from `0.2561` to `0.3787` (`k = 2`), splitting customers into Standard Buyers (91) and High-Value Buyers (59).

14. **Explain anomaly detection and the perfect synthetic test result.**
    On V2 (`10,000` rows, `50` anomalies), `IsolationForest` on raw features achieved only `0.4211` test F1 because normal Laptop orders overshadowed Mouse anomalies in raw `Revenue`. Engineering leakage-free domain consistency ratios (`Profit_Margin`, `Implied_Price_Ratio`, `Cost_to_Revenue_Ratio`, `log1p`) yielded `1.0000` test F1 (`[[1990, 0], [0, 10]]`). However, that `1.0` score occurs because V2 injects `5×` revenue spikes (`Profit_Margin` gap `0.45` vs `0.85`). In sensitivity tests with subtle `1.35×` spikes, `Domain_IF` F1 dropped realistically to `0.444`.

15. **How did you avoid data leakage?**
    Chronological splits for time series, `.shift(1)` before rolling averages, dropping `Transaction_ID` and `Anomaly_Truth` before all anomaly transforms, fitting `StandardScaler` and tuning `contamination` / Z-score thresholds exclusively on the validation split, and keeping the held-out test split untouched until final evaluation.

16. **How does authentication work?**
    Argon2 password hashing (`pwdlib`), PyJWT HS256 access tokens requiring `sub` and `exp`, `sessionStorage` token persistence verified on refresh via `/api/auth/me`, and Axios `401` interception that clears expired sessions without login redirect loops.

17. **How is dataset ownership enforced?**
    All protected routes use `Depends(get_current_user)`, and dataset/analytics/AI/report routes call `get_owned_dataset_or_404(db, dataset_id, current_user)` which filters by `Dataset.user_id == current_user.id`. Cross-user and `user_id = NULL` legacy requests return `404`.

18. **How did you improve frontend bundle size?**
    Added `React.lazy()` and `<Suspense>` route splitting in `App.jsx` so Recharts and `SafeMarkdown` load on demand—cutting the initial JS bundle by 64% (`925.95 kB` → `331.20 kB`) and eliminating Vite chunk warnings.

19. **How did you optimize inference?**
    Added `@lru_cache` in `prediction_service.py` for static processed CSV reads (returning `.copy()`) and static anomaly scoring (`detect_anomalies` warm latency dropped from `0.2209s` to `<1ms`), cached per-dataset ML results in `analysis_results`, and added DB indexes on `user_id` and `dataset_id`.

20. **How do Docker and CI work?**
    Backend uses non-root `python:3.9-slim` with production-only `requirements.txt`; frontend uses multi-stage Node 22 + `nginx:1.27-alpine` with SPA `try_files` and `/api/` proxying. GitHub Actions (`ci.yml`) runs compile checks, 53 SQLite pytest checks, `oxlint`, Vite build, 13 Chromium Playwright tests, and Docker build validation on pushes/PRs to `main`.

21. **What are the current limitations?**
    Static ML models were evaluated on synthetic V2 data (modest daily forecasting R², idealized anomaly spikes); uploaded CSV analytics run synchronously per request; stateless JWTs have no server revocation list; and Docker builds were validated via YAML/CI config only because Docker Engine is unavailable locally.

22. **What would you improve with more time?**
    Retrain on real historical sales data with rolling-origin CV, add weekly forecast aggregations, move large CSV analytics to a background worker queue, add Alembic migrations, and run full container/cloud deployment (Phase 5.5).

---

## 3. Five Challenging Follow-Up Questions (With Honest Answers)

1. **"Wait—your anomaly detection report shows F1 = 1.00. Isn't that overfitting or data leakage?"**
   > Good catch to challenge! We actually ran an independent leakage audit (`evaluate_models.py` + `test_security_and_performance.py`). `Anomaly_Truth` and `Transaction_ID` are strictly excluded, there are 0 duplicate rows, and `contamination=0.005` was tuned on a separate validation set. The `1.00` F1 happens because the V2 synthetic dataset creates anomalies by multiplying `Revenue` by `5×` without changing `Cost`, creating a `0.40` gap in `Profit_Margin` (`0.25–0.45` vs `0.85–0.89`). When we ran a sensitivity test with subtle `1.35×` spikes, F1 dropped to `0.444`, proving the `1.0` result is a property of the synthetic benchmark, not real-world accuracy.

2. **"Your forecasting R² is only 0.1491—why keep a model with low R²?"**
   > Because daily transaction counts average ~13.7 orders spanning `₹900` mice to `₹585,000` multi-laptop orders, creating high irreducible daily variance. Still, we evaluated against Naive (`R² = -0.9497`), Seasonal Naive (`-0.9365`), 7-day Moving Average (`-0.0342`), and Random Forest (`0.0846`). `Ridge(alpha=50)` genuinely improved MAE and R² across both validation/test and 7-day recursive rollouts by extrapolating the trend, and we document the modest R² honestly rather than hiding it or fabricating higher numbers.

3. **"Why store JWTs in `sessionStorage` instead of `localStorage` or HttpOnly cookies?"**
   > `sessionStorage` avoids persisting tokens indefinitely across browser restarts (unlike `localStorage`), while staying simple for a Vite SPA + cross-origin FastAPI prototype without CSRF cookie complexity. We mitigated XSS risk by sanitizing Markdown (`SafeMarkdown` with no raw HTML and blocked `javascript:` links), adding `X-Content-Type-Options: nosniff`, and configuring strict CORS. For high-security production, migrating to `HttpOnly; Secure; SameSite=Lax` cookies would be the next step.

4. **"Why did you return `404` instead of `403` when User B requests User A's dataset?"**
   > Returning `404` prevents resource enumeration (IDOR probing)—User B cannot tell whether `dataset_id = 42` exists and belongs to someone else or does not exist at all.

5. **"If you upload a 10 MB CSV, could FastAPI block the event loop during Pandas/Scikit-learn execution?"**
   > Yes, synchronous `def` routes in FastAPI run in AnyIO's worker threadpool (`analytics.py`, `ai.py`, `reports.py`, `list_datasets`), whereas `upload_dataset` and `clean_dataset` are `async def` and currently call Pandas synchronously after reading bytes. Making `read_csv`/cleaning run via `run_in_threadpool` or an async job queue is a clear scalability improvement for heavy concurrent uploads.
