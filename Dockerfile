FROM node:22-bookworm-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FASTEMBED_CACHE_PATH=/opt/fastembed \
    HF_HOME=/opt/fastembed/hf \
    PORT=8080
RUN useradd --system --uid 10001 --no-create-home app \
    && install -d -o app /opt/fastembed
WORKDIR /app
COPY backend/pyproject.toml ./
COPY backend/app ./app
COPY backend/ingest ./ingest
RUN pip install --no-cache-dir .
COPY --from=web /web/dist ./app/static
USER app
# The e5 model is registered by app.rag.embed, so load it through the app.
# Downloading as the runtime user avoids a second copy from a later chown.
RUN python -c "from app.rag.embed import Embedder; Embedder()"
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
