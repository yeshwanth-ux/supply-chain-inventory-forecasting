FROM python:3.11-slim-bookworm

ARG APP_UID=1000
ARG APP_GID=1000

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app

RUN apt-get update \
    && apt-get install --no-install-recommends -y unixodbc \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid "${APP_GID}" app \
    && useradd --uid "${APP_UID}" --gid app --create-home app

WORKDIR /app

COPY requirements-docker.txt ./requirements-docker.txt
RUN python -m pip install --requirement requirements-docker.txt

COPY --chown=app:app src ./src
COPY --chown=app:app docker/app/entrypoint.sh /usr/local/bin/supply-chain-entrypoint

RUN chmod 0755 /usr/local/bin/supply-chain-entrypoint \
    && mkdir -p /app/data/processed /app/models /app/reports \
    && chown -R app:app /app

USER app

ENTRYPOINT ["supply-chain-entrypoint"]
CMD ["python", "-m", "src.pipeline.run_pipeline", "--input-dir", "/app/data/synthetic", "--staging-dir", "/app/data/processed/docker/staging", "--output-dir", "/app/data/processed/docker/etl", "--load-postgres"]
