FROM python:3.12-slim
RUN useradd --uid 10001 --no-create-home day && install -d -o day -g day -m 700 /data
COPY server/requirements.txt /tmp/
RUN pip install --no-cache-dir --require-hashes --only-binary :all: -r /tmp/requirements.txt
COPY server/__init__.py server/app.py server/db.py server/google.py server/pages.py server/metrics.py \
     server/backup.py /srv/server/
WORKDIR /srv
USER day
VOLUME /data
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DAY_METRICS_PORT=9000
# No access log: addresses and one-time codes don't belong on a disk. The proxy in
# front is the only one that can reach this port, and it sets X-Forwarded-For itself.
CMD ["uvicorn", "--factory", "server.app:create_app", "--host", "0.0.0.0", "--port", "8000", \
     "--no-access-log", "--no-server-header", "--proxy-headers", "--forwarded-allow-ips", "*"]
