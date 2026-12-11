# ANVAYA — System Architecture

This document describes the architecture of ANVAYA as implemented across the React/Vite frontend, FastAPI backend, machine learning pipeline, Groq AI integration, and SQLAlchemy/PostgreSQL persistence layer.

---

## 1. High-Level Architecture Diagram

```mermaid
flowchart LR
    U["Business User (Browser)"] --> FE["React 19 + Vite SPA"]

    subgraph Frontend["Frontend (frontend/src)"]
        FE --> AUTH_CTX["AuthContext + ProtectedRoute"]
        FE --> API_JS["Centralized Axios Client (api.js)"]
        FE --> CHARTS["Recharts + SafeMarkdown"]
    end

    API_JS -->|"HTTPS / Bearer JWT"| MW["FastAPI Middleware (CORS, Security Headers, X-Request-ID)"]

    subgraph Backend["Backend API (backend/app)"]
        MW --> R_AUTH["Auth Routes (/api/auth)"]
        MW --> R_DATA["Upload, Clean & Datasets (/api/upload, /clean, /datasets)"]
        MW --> R_AN["Analytics Routes (/api/analytics)"]
        MW --> R_AI["AI Routes (/api/ai)"]
        MW --> R_REP["Reports Routes (/api/reports)"]

        R_AUTH --> S_AUTH["auth_service (Argon2 + PyJWT)"]
        R_DATA --> FS["Sanitized CSV Storage (UPLOAD_DIR)"]
        R_AN --> S_ML["dataset_analytics.py & prediction_service.py"]
        R_AI --> S_AI["ai_service.py (build_business_context)"]
        R_REP --> R_REP_BL["Markdown Report Builder"]
    end

    S_AI -->|"Aggregated Stats Only (No Raw Rows / PII)"| GROQ["Groq Chat Completions API"]
    S_ML -->|"Models & Processed CSVs"| ART["backend/models/*.pkl"]

    R_AUTH --> DB[("Neon PostgreSQL / SQLite (QA)")]
    R_DATA --> DB
    R_AN --> DB
    R_AI --> DB
    R_REP --> DB
```

---

## 2. Frontend Architecture

- **Routing & Code Splitting ([App.jsx](file:///d:/anvaya-ai/frontend/src/App.jsx)):** Uses `BrowserRouter` with `React.lazy()` and `<Suspense>` to split `LoginPage`, `SignupPage`, `WorkspacePage`, `AnalyticsPage`, `AIInsightsPage`, and `ReportsPage` into separate chunks, keeping the initial bundle (`331.20 kB`) free of heavy charting and markdown libraries until needed.
- **Session & Route Guards ([AuthContext.jsx](file:///d:/anvaya-ai/frontend/src/context/AuthContext.jsx), [ProtectedRoute.jsx](file:///d:/anvaya-ai/frontend/src/components/ProtectedRoute.jsx)):** Stores the JWT access token in `sessionStorage` (`anvaya_access_token`), verifies existing tokens once on reload via `GET /api/auth/me`, clears invalid sessions on `401`, and shares the active `selectedDatasetId` across pages via `sessionStorage`.
- **Centralized API Client ([api.js](file:///d:/anvaya-ai/frontend/src/api.js)):** Attaches `Authorization: Bearer <token>` on outgoing requests, dispatches an `anvaya:unauthorized` event on `401` (excluding `/api/auth/login` and `/api/auth/signup` to prevent redirect loops), and normalizes `400/401/403/404/409/422/429/5xx` errors via `extractErrorMessage()`.
- **Safe Rendering ([SafeMarkdown.jsx](file:///d:/anvaya-ai/frontend/src/components/SafeMarkdown.jsx)):** Renders AI insights and Markdown reports using `react-markdown` with no raw HTML plugin and a strict `urlTransform` allowing only `http:`, `https:`, `mailto:`, and relative links.

---

## 3. Backend Architecture

- **FastAPI Entry Point ([main.py](file:///d:/anvaya-ai/backend/app/main.py)):** Registers `analytics_router`, `auth_router`, `ai_router`, and `reports_router`, attaches CORS (explicit origin allowlist, never `"*"` with credentials), adds HTTP security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`), assigns `X-Request-ID` per request with structured logging, and catches unhandled exceptions with a generic `500` JSON payload.
- **Health Checks:**
  - `GET /api/health` — Fast liveness probe (`{"status": "healthy", "application": "ANVAYA"}`).
  - `GET /api/health/ready` — Readiness probe executing `SELECT 1` against the configured database (`200` ready or `503` not ready without exposing connection strings).

---

## 4. Core Request Flows

### Authentication Flow
1. User submits `/api/auth/signup` or `/api/auth/login`.
2. `auth.py` validates input via Pydantic (`EmailStr`, password `8–128` chars, trimmed name `>= 2` chars), hashes/verifies passwords using Argon2 (`pwdlib`), and issues an HS256 JWT containing `sub` (user ID) and `exp`.
3. Protected routes depend on `get_current_user`, which decodes the JWT (`require: ["sub", "exp"]`) and verifies the user still exists in `users`.

### Dataset Upload & Processing Flow
1. `POST /api/upload` validates `.csv` extension via `sanitize_filename()`, enforces the `10 MB` cap (`MAX_UPLOAD_BYTES`), rejects binary `\x00` bytes and malformed encodings, and parses with Pandas.
2. Computes row/column counts, missing/duplicate totals, 10-row preview, numeric summary, and optional `Region`/`Category` revenue breakdowns.
3. `save_dataset()` inserts the `datasets` row (`user_id = current_user.id`), writes `dataset_<id>.csv` inside `UPLOAD_DIR` verified via `resolve_safe_upload_path()`, and updates `status = "ready"` (rolling back and removing temp files on failure).

### Deterministic ML Inference vs LLM Explanation
ANVAYA strictly separates numerical ML computation from natural-language generation:

| Concern | Component | Behavior |
|---|---|---|
| **Deterministic ML & Math** | `dataset_analytics.py`, `prediction_service.py` | Computes forecasts (`RandomForestRegressor` / `Ridge`), customer clusters (`KMeans`), and anomalies (`IsolationForest`) deterministically in Python/Scikit-learn. Results are cached in `analysis_results`. |
| **LLM Explanation** | `ai_service.py` + Groq API | Never trains models or computes metrics. `build_business_context()` strips identifier keys (`Customer_ID`, `Transaction_ID`, `email`, raw `rows`/`anomalies`) and passes only aggregated metrics to Groq to generate executive Markdown explanations. |

### Report Generation & Download Flow
1. `POST /api/reports/datasets/{dataset_id}` verifies dataset ownership (`get_owned_dataset_or_404`), gathers the latest cached forecast, segmentation, anomaly, and AI insight records from `analysis_results`, formats a structured Markdown report, and saves it in `reports`.
2. `GET /api/reports/{report_id}/download` verifies both report existence and dataset ownership, then returns a `StreamingResponse` (`text/markdown`) with `Content-Disposition: attachment`.
3. The frontend downloads reports using `api.get(..., { responseType: "blob" })` so the JWT `Authorization` header is attached (never `window.open()`).

---

## 5. Target Deployment Architecture (Planned for Phase 5.5 — Not Yet Deployed)

- **Frontend Container (`frontend/Dockerfile`):** Multi-stage Node 22 build served by `nginx:1.27-alpine`, handling SPA history fallback (`try_files`) and proxying `/api/` to the backend service over the container network.
- **Backend Container (`backend/Dockerfile`):** Non-root `appuser` on `python:3.9-slim`, running Uvicorn (`--host 0.0.0.0 --port 8000`) with a persistent volume for `/app/uploads` and externalized `DATABASE_URL` pointing to Neon PostgreSQL.
