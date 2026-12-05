FROM docker.io/apache/airflow:2.11.0-python3.11
USER root
COPY requirements.dbt.lock /tmp/requirements.dbt.lock
RUN python -m venv /opt/dbt-venv \
    && /opt/dbt-venv/bin/pip install --no-cache-dir -r /tmp/requirements.dbt.lock
ENV DBT_PROFILES_DIR=/app/dbt DBT_SEND_ANONYMOUS_USAGE_STATS=false PYTHONUNBUFFERED=1
RUN install -d -o airflow -g root -m 0775 /var/dbt/target /var/dbt/logs
USER airflow
