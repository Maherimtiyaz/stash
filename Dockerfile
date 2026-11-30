# Stash in one image: the web app is built, then served by the Python server.
# Build: docker build -t stash .     Run: see deploy/docker-compose.yml

FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --ignore-scripts
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ app/
COPY scripts/ scripts/
COPY --from=web /web/dist frontend/dist
# The database lives on a mounted volume so it survives rebuilds.
RUN useradd --uid 10001 --no-create-home stash && mkdir -p /data && chown stash /data
USER stash
ENV DB_PATH=/data/stash.db FRONTEND_DIST=/srv/frontend/dist APP_ENV=production TRUST_PROXY=1
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=4)"
# One process: the reminder worker runs inside it, so don't add --workers.
CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
