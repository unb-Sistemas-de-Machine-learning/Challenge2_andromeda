
FROM apache/airflow:2.10.5-python3.12

ARG AIRFLOW_VERSION=2.10.5
ARG PYTHON_VERSION=3.12

ENV PIP_TIMEOUT=180 \
    PIP_RETRIES=10

COPY docker/airflow/requirements.txt /requirements.txt
COPY --chown=airflow:root shared/ /opt/airflow/shared/

RUN pip install --no-cache-dir \
    "apache-airflow==${AIRFLOW_VERSION}" \
    --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-${AIRFLOW_VERSION}/constraints-${PYTHON_VERSION}.txt" \
    -r /requirements.txt /opt/airflow/shared \
    && pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu \
    "torch==2.5.1+cpu" \
    && pip check
