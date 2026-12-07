FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY dayone ./dayone
COPY method ./method
RUN uv sync --frozen --no-dev
ENV TRANSPORT=http DAYONE_DATA_DIR=/tmp/dayone
CMD ["uv", "run", "--no-dev", "python", "-m", "dayone.server"]
