FROM node:22-bookworm-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend ./
# Public Supabase values. Hosts that build from git (no .env.production) pass them as build args.
ARG VITE_SUPABASE_URL
ARG VITE_SUPABASE_ANON_KEY
# Optional. Turns on the sign-in CAPTCHA.
ARG VITE_TURNSTILE_SITE_KEY
# Only written when given, so an empty arg never overrides frontend/.env.production.
RUN if [ -n "$VITE_SUPABASE_URL" ] && [ -n "$VITE_SUPABASE_ANON_KEY" ]; then \
      printf 'VITE_SUPABASE_URL=%s\nVITE_SUPABASE_ANON_KEY=%s\n' "$VITE_SUPABASE_URL" "$VITE_SUPABASE_ANON_KEY" > .env.production; \
    fi \
    && npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080
# The base image can lag behind Debian's security fixes.
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/*
RUN useradd --system --uid 10001 --no-create-home app
WORKDIR /app
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir --require-hashes -r requirements.txt
COPY backend/pyproject.toml ./
COPY backend/app ./app
COPY backend/ingest ./ingest
RUN pip install --no-cache-dir --no-deps .
COPY --from=web /web/dist ./app/static
RUN python -m app.pages app/static
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
