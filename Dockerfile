# syntax=docker/dockerfile:1
FROM python:3.12-slim AS build

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /build
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
RUN python -m pip install --upgrade pip build && python -m build --wheel --outdir /build/dist

FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    BAY_DATA_DIR=/data

RUN groupadd --system --gid 10001 bay \
    && useradd --system --uid 10001 --gid bay --home-dir /data --shell /usr/sbin/nologin bay \
    && mkdir -p /data && chown bay:bay /data

COPY --from=build /build/dist/*.whl /tmp/dist/
RUN python -m pip install --no-cache-dir --no-deps /tmp/dist/*.whl \
    && python -m pip install --no-cache-dir click pydantic structlog prometheus-client tomli \
    && rm -rf /tmp/dist

USER bay
WORKDIR /data
VOLUME ["/data"]

HEALTHCHECK --interval=60s --timeout=10s --start-period=5s --retries=3 \
    CMD ["bay", "health"]

ENTRYPOINT ["bay"]
CMD ["--help"]
