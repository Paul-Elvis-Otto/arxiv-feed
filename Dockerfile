FROM nginx:stable-alpine AS web
COPY nginx.conf /etc/nginx/conf.d/default.conf

FROM ghcr.io/astral-sh/uv:python3.12-trixie-slim AS scheduler
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends tzdata && rm -rf /var/lib/apt/lists/*
ENV PYTHONUNBUFFERED=1 UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --no-dev
COPY main.py scheduler.py ./
ENTRYPOINT ["uv", "run", "--no-sync"]
CMD ["scheduler.py"]
