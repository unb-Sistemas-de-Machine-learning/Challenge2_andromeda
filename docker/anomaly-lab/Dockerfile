FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
WORKDIR /app

COPY shared /app/shared
COPY experiments /app/experiments

RUN pip install --no-cache-dir \
    "/app/shared" \
    "mlflow-skinny==2.20.3" \
    "psycopg[binary]>=3.2,<4" \
    && pip check

CMD ["python", "-m", "experiments.anomalies.runner"]
