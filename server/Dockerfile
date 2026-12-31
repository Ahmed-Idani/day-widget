# The install page, put together the same way as for a preview. Only its files go into the image.
FROM --platform=$BUILDPLATFORM python:3.15-alpine@sha256:13776e2caf0d34b5e76aedb7cec8682d4912b694e2cfda15ec7391124c1d211b AS site
RUN apk add --no-cache bash
COPY site /src/site
RUN bash /src/site/build.sh /out

# Alpine: a tenth of the packages of Debian's image, so a tenth of what can have holes.
FROM python:3.15-alpine@sha256:13776e2caf0d34b5e76aedb7cec8682d4912b694e2cfda15ec7391124c1d211b
RUN apk upgrade --no-cache && adduser -D -H -u 10001 day
COPY server/requirements.txt /tmp/
# pip is only needed here: what isn't there can't be used by somebody who gets in
RUN pip install --no-cache-dir --require-hashes --only-binary :all: -r /tmp/requirements.txt \
    && pip uninstall -y -q --root-user-action=ignore pip && rm /tmp/requirements.txt
COPY server/__init__.py server/app.py server/db.py server/google.py server/pages.py server/metrics.py \
     server/migrate.py server/from_sqlite.py server/site.py server/help.py server/help_data.py \
     server/help_pages.py server/help_admin.py /srv/server/
COPY server/look /srv/server/look
COPY server/migrations /srv/server/migrations
COPY server/panel /srv/server/panel
COPY --from=site /out /srv/site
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
ARG DAY_VERSION=dev
ENV DAY_VERSION=$DAY_VERSION
