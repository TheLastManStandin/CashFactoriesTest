FROM node:24-slim AS ui
WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/src src
COPY frontend/index.html frontend/tsconfig.json frontend/vite.config.ts ./
RUN npm run build

FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim
WORKDIR /backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev
COPY backend/app app
COPY backend/migrations migrations
COPY backend/fixtures/demo fixtures/demo
COPY --from=ui /frontend/dist /frontend/dist
ENV DATA_DIR=/data MODEL_DIR=/models HF_HOME=/models
CMD [".venv/bin/python","-m","uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]
