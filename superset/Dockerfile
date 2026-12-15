FROM docker.io/apache/superset:6.0.0
USER root
COPY . /tmp/drivers/
RUN . /app/.venv/bin/activate && \
    if ls /tmp/drivers/*.whl >/dev/null 2>&1; then \
        uv pip install --no-index --find-links /tmp/drivers psycopg2-binary==2.9.10; \
    else \
        uv pip install psycopg2-binary==2.9.10; \
    fi
USER superset
