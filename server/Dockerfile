FROM python:3.12-slim
RUN useradd --uid 10001 --no-create-home day
COPY server/requirements.txt /tmp/
RUN pip install --no-cache-dir --require-hashes --only-binary :all: -r /tmp/requirements.txt
COPY server/__init__.py server/app.py server/db.py server/google.py server/pages.py server/metrics.py \
     server/migrate.py server/from_sqlite.py server/help.py server/help_data.py server/help_pages.py /srv/server/
COPY server/migrations /srv/server/migrations
WORKDIR /srv
USER 10001
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DAY_METRICS_PORT=9000
# No access log: addresses and one-time codes don't belong on a disk. The proxy in
# front is the only one that can reach this port, and it sets X-Forwarded-For itself.
# Only a proxy on a private (Docker) network is believed, and only its own entry, the
# last one: what a visitor writes in that header must not get him new rate limits.
CMD ["uvicorn", "--factory", "server.app:create_app", "--host", "0.0.0.0", "--port", "8000", \
     "--no-access-log", "--no-server-header", "--proxy-headers", \
     "--forwarded-allow-ips", "10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,fc00::/7", \
     "--limit-concurrency", "500"]
