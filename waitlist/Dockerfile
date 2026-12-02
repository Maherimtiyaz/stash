# The waitlist service on its own. Build context is this folder only, so nothing from
# the product (app/, frontend/) is in this image, and product changes never rebuild it.
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY waitlist_service/ waitlist_service/
RUN useradd --uid 10002 --no-create-home waitlist
USER waitlist
# Its own PostgreSQL database, reached through WAITLIST_DATABASE_URL (deploy/waitlist.env).
ENV WAITLIST_ENV=production WAITLIST_TRUST_PROXY=1
EXPOSE 8100
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8100/waitlist/healthz', timeout=4)"
CMD ["uvicorn", "waitlist_service.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8100", "--proxy-headers", "--forwarded-allow-ips", "*"]
