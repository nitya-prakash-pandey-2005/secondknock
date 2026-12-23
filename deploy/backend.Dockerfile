# The API, the worker and the migration step: one image, three commands.
FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim@sha256:531f855bda2c73cd6ef67d56b733b357cea384185b3022bd09f05e002cd144ca AS build
ENV UV_PROJECT_ENVIRONMENT=/app/.venv UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY backend/pyproject.toml backend/uv.lock ./
# Installing our own package would download a build tool that is not in the lock file.
# PYTHONPATH below does the same job.
RUN uv sync --locked --no-dev --no-install-project

FROM python:3.13-slim-bookworm@sha256:e7eb637a371cde6969075753238611dfda78dc9eeea4b5790708ebf4f1addee7
RUN python -m pip uninstall --yes --quiet --root-user-action=ignore pip
WORKDIR /app
COPY --from=build /app/.venv .venv
COPY backend/alembic.ini ./
COPY backend/migrations migrations
COPY backend/src src
COPY deploy/db/migrate.py deploy/db/grants.sql ./
ENV PATH=/app/.venv/bin:$PATH PYTHONPATH=/app/src PYTHONUNBUFFERED=1
# The file system is read-only when it runs, so compile now.
RUN python -m compileall -q src migrations
USER 10001:10001
CMD ["python", "-m", "secondknock.api.app"]
