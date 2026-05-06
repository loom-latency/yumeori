# syntax=docker/dockerfile:1

FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV UV_LINK_MODE=copy
ARG YUMEORI_SYNC_EXTRAS="--extra dev"

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends libatomic1 \
    && rm -rf /var/lib/apt/lists/*

RUN python -m pip install --no-cache-dir uv==0.10.4

COPY pyproject.toml uv.lock README.md LICENSE ./
COPY src ./src
COPY tests ./tests

RUN uv sync --frozen $YUMEORI_SYNC_EXTRAS
RUN ln -s .venv .venv-verify

CMD ["uv", "run", "yumeori", "--help"]
