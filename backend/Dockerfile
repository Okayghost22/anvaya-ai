FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    ANVAYA_UPLOAD_DIR=/app/uploads/datasets

WORKDIR /app

RUN addgroup --system appuser && adduser --system --ingroup appuser appuser

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY models/*.pkl ./models/
COPY generate_dataset_v2.py prepare_data.py init_db.py ./
RUN python generate_dataset_v2.py && python prepare_data.py && \
    rm -f generate_dataset_v2.py prepare_data.py data/sample_business_data_v2.csv \
    data/processed/anomaly_features.csv data/processed/anomaly_predictions.csv \
    data/processed/customer_segments.csv data/processed/forecast_model_comparison.csv \
    data/processed/forecast_predictions.csv

RUN mkdir -p /app/uploads/datasets && chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
