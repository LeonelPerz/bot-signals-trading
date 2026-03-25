# ---- Stage 1: Build Python dependencies ----
FROM python:3.12-slim AS deps-builder

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends git gcc && \
    rm -rf /var/lib/apt/lists/*

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY pyproject.toml ./
COPY src/ ./src/

RUN pip install --no-cache-dir . && \
    pip uninstall -y pip setuptools && \
    find /opt/venv -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null; \
    find /opt/venv -type d -name tests -exec rm -rf {} + 2>/dev/null; \
    find /opt/venv -name "*.dist-info" -type d -exec sh -c 'cd "$1" && rm -f top_level.txt RECORD' _ {} \; 2>/dev/null; \
    true

# ---- Stage 2: Build frontend ----
FROM node:20-alpine AS frontend-builder

WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --ignore-scripts
COPY frontend/ ./
RUN npm run build

# ---- Stage 3: Minimal runtime base (no git, no gcc, no pip) ----
FROM python:3.12-slim AS runtime

WORKDIR /app

COPY --from=deps-builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY src/ ./src/

ENV PYTHONPATH=/app/src
ENV PYTHONUNBUFFERED=1

# -----------------------------------------------------------
FROM runtime AS api

COPY --from=frontend-builder /build/dist /app/frontend/dist

EXPOSE 8001
CMD ["uvicorn", "api.app:app", "--host", "0.0.0.0", "--port", "8001"]

# -----------------------------------------------------------
FROM runtime AS classifier

EXPOSE 8000
CMD ["uvicorn", "classifier.app:app", "--host", "0.0.0.0", "--port", "8000"]

# -----------------------------------------------------------
FROM runtime AS bot

CMD ["python", "src/main.py"]
