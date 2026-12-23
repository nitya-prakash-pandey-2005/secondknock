# Development and test image. Production uses its own image.
FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim
RUN apt-get update \
  && apt-get install -y --no-install-recommends git \
  && rm -rf /var/lib/apt/lists/* \
  && git config --system --add safe.directory /repo
ENV UV_PROJECT_ENVIRONMENT=/venv UV_CACHE_DIR=/uv-cache UV_LINK_MODE=copy PYTHONDONTWRITEBYTECODE=1
WORKDIR /repo/backend
