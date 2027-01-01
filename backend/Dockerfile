FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked
ENV PATH="/app/.venv/bin:$PATH"
COPY . .
CMD ["uvicorn","config.asgi:application","--host","0.0.0.0","--port","8000"]
