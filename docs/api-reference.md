# ANVAYA — API Reference

All endpoints are served by FastAPI (`backend/app/main.py` and `backend/app/routes/`). Interactive OpenAPI documentation is available at `/docs` (Swagger UI) and `/redoc`.

- **Authentication:** Protected endpoints require `Authorization: Bearer <access_token>`. Missing, malformed, expired, or unknown-user tokens return `401 Unauthorized`.
- **Ownership Rules:** Dataset-scoped and report-scoped routes enforce `get_owned_dataset_or_404`. Accessing another user's dataset/report—or a legacy record with `user_id = NULL`—returns `404 Not Found`.

---

## 1. System & Health Endpoints

| Method | Endpoint | Auth | Purpose & Response |
|---|---|---|---|
| `GET` | `/` | Public | Root status: `{"message": "Welcome to ANVAYA", "status": "running"}` |
| `GET` | `/api/health` | Public | Liveness check: `{"status": "healthy", "application": "ANVAYA"}` |
| `GET` | `/api/health/ready` | Public | Readiness check (`SELECT 1`): `200` `{"status": "ready", "application": "ANVAYA", "database": "connected"}` or `503` `{"status": "not_ready", "application": "ANVAYA", "database": "unavailable"}` |

---

## 2. Authentication (`/api/auth`)

### `POST /api/auth/signup`
- **Auth:** Public
- **Request JSON:** `{"name": "string (2-100 chars)", "email": "EmailStr", "password": "string (8-128 chars)"}`
- **200 Response:** `{"message": "Account created successfully.", "access_token": "<jwt>", "token_type": "bearer", "user": {"id", "name", "email"}}`
- **Errors:** `409` duplicate email; `422` validation failure (short password, invalid email, blank name).

### `POST /api/auth/login`
- **Auth:** Public
- **Request JSON:** `{"email": "EmailStr", "password": "string"}`
- **200 Response:** `{"message": "Login successful.", "access_token": "<jwt>", "token_type": "bearer", "user": {"id", "name", "email"}}`
- **Errors:** `401` `Incorrect email or password.`; `422` invalid email format.

### `GET /api/auth/me`
- **Auth:** Bearer JWT required
- **200 Response:** `{"id": int, "name": str, "email": str}` (never returns `password_hash`)
- **Errors:** `401` invalid/expired token or missing user.

---

## 3. Dataset Management

### `POST /api/upload`
- **Auth:** Bearer JWT required
- **Request:** `multipart/form-data` with `file` (`.csv`, max `10 MB`)
- **200 Response:**
  ```json
  {
    "dataset_id": 1,
    "filename": "sales.csv",
    "rows": 100,
    "columns_count": 5,
    "column_names": ["..."],
    "missing_values": 0,
    "duplicate_rows": 0,
    "preview": [{ "...": "..." }],
    "numeric_summary": { "...": { "count": 100, "mean": 0 } },
    "revenue_by_region": [{ "name": "North", "revenue": 5000.0 }],
    "revenue_by_category": [{ "name": "Electronics", "revenue": 8000.0 }]
  }
  ```
- **Errors:** `400` non-CSV, invalid filename, >10 MB, empty CSV, binary null bytes, malformed CSV; `401` unauthenticated; `500` storage error.

### `POST /api/clean`
- **Auth:** Bearer JWT required
- **Request:** `multipart/form-data` with `file` (`.csv`, max `10 MB`)
- **200 Response:** `{"filename", "original_rows", "cleaned_rows", "duplicates_removed", "missing_values_before", "missing_values_after", "rows_removed", "cleaned_preview"}`
- **Errors:** `400` invalid/empty/oversized/malformed CSV; `401` unauthenticated.

### `GET /api/datasets`
- **Auth:** Bearer JWT required
- **200 Response:** Array of datasets owned by `current_user`: `[{"id", "filename", "rows", "columns", "status", "created_at"}]`

### `DELETE /api/datasets/{dataset_id}`
- **Auth:** Bearer JWT + Ownership required
- **200 Response:** `{"message": "Dataset deleted successfully.", "dataset_id": int}` (deletes associated `reports`, `analysis_results`, `datasets` row, and CSV file on disk inside `UPLOAD_DIR`)
- **Errors:** `401` unauthenticated; `404` missing or unowned dataset; `500` DB error.

---

## 4. Analytics (`/api/analytics`)

### Static Demo Endpoints (Public)
- `GET /api/analytics/forecast?days=7` (`1 <= days <= 30`) — Forecasts using static V2 `sales_forecast.pkl`.
- `GET /api/analytics/segments` — Customer segments using static V2 `customer_segmentation.pkl`.
- `GET /api/analytics/anomalies?limit=50` (`1 <= limit <= 500`) — Anomalies using static V2 `anomaly_detection.pkl`.

### Authenticated Dataset Analytics (Bearer JWT + Ownership required)
All endpoints cache results in `analysis_results` unless `?refresh=true` is passed.

| Method | Endpoint | Query Params | Response & Errors |
|---|---|---|---|
| `GET` | `/api/analytics/datasets/{dataset_id}/forecast` | `days` (`1..30`, default `7`), `refresh` (`bool`) | `{"dataset_id", "analysis_type", "available", ..., "cached"}`; `400` file/data load error, `404` missing/unowned, `422` invalid `days` |
| `GET` | `/api/analytics/datasets/{dataset_id}/segments` | `refresh` (`bool`) | `{"dataset_id", "analysis_type": "segmentation", "available", ..., "cached"}`; `400` load error, `404` missing/unowned |
| `GET` | `/api/analytics/datasets/{dataset_id}/anomalies` | `limit` (`1..500`, default `50`), `refresh` (`bool`) | `{"dataset_id", "analysis_type", "available", ..., "cached"}`; `400` load error, `404` missing/unowned, `422` invalid `limit` |
| `GET` | `/api/analytics/datasets/{dataset_id}/history` | — | `{"dataset_id", "total_saved_analyses", "history": [{"id", "analysis_type", "created_at", "results"}]}` (latest 50); `404` missing/unowned |

---

## 5. AI Insights (`/api/ai`)

### `POST /api/ai/datasets/{dataset_id}/insights`
- **Auth:** Bearer JWT + Ownership required
- **Behavior:** Reads cached analytics (`forecast_*`, `segmentation`, `anomaly_detection_*`), strips raw identifiers via `build_business_context`, calls Groq, and persists `"ai_insights"` in `analysis_results`.
- **200 Response:** `{"dataset_id", "analysis_type": "ai_insights", "insights": "<markdown>", "status": "success"}`
- **Errors:** `400` `"Generate analytics before requesting AI insights."`; `404` missing/unowned dataset; `429` Groq rate limit; `503` missing `GROQ_API_KEY`; `502` upstream AI failure.

### `GET /api/ai/datasets/{dataset_id}/history`
- **Auth:** Bearer JWT + Ownership required
- **200 Response:** `{"dataset_id", "total", "history": [{"id", "created_at", "insights"}]}` (latest 30).

---

## 6. Business Reports (`/api/reports`)

| Method | Endpoint | Auth & Ownership | Purpose & Response |
|---|---|---|---|
| `POST` | `/api/reports/datasets/{dataset_id}` | JWT + Dataset Owner | Generates Markdown report from cached analytics/AI insights (`400` if no analytics exist). Returns `{"status", "message", "report_id", "dataset_id", "title", "content", "created_at"}`. |
| `GET` | `/api/reports/datasets/{dataset_id}` | JWT + Dataset Owner | Lists saved reports for dataset: `{"dataset_id", "total", "reports": [{"id", "title", "created_at"}]}`. |
| `GET` | `/api/reports/{report_id}` | JWT + Owner via Report's Dataset | Returns full report JSON: `{"id", "dataset_id", "title", "content", "created_at"}`; `404` if missing or owned by another user. |
| `GET` | `/api/reports/{report_id}/download` | JWT + Owner via Report's Dataset | Streams UTF-8 Markdown (`media_type="text/markdown"`) with `Content-Disposition: attachment; filename="anvaya_report_<id>.md"`. |
