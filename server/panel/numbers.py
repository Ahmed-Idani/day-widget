"""How the server is doing, from Prometheus. What can't be read is None, and shown as unknown: never as fine."""
import concurrent.futures
import json
import urllib.parse
import urllib.request

ROOT = 'mountpoint="/"'


def queries(env):
    day = f'{{env="{env}", route!="/health"}}'
    pods = f'namespace="day-{env}", pod=~"day-.*"'
    return {
        "up": f'count(up{{job="day", env="{env}"}} == 1) or vector(0)',
        "wanted": f'max(kube_deployment_spec_replicas{{namespace="day-{env}", deployment="day"}})',
        "db": f'min(day_db_up{{env="{env}"}})',
        "slow": f"histogram_quantile(0.95, sum by (le) (rate(day_request_seconds_bucket{day}[1h])))",
        "failed": f'sum(increase(day_requests_total{{env="{env}", status=~"5.."}}[1h])) or vector(0)',
        "cpu": '1 - avg(rate(node_cpu_seconds_total{mode="idle"}[5m]))',
        "free": "node_memory_MemAvailable_bytes", "memory": "node_memory_MemTotal_bytes",
        "disk_free": f"node_filesystem_avail_bytes{{{ROOT}}}", "disk": f"node_filesystem_size_bytes{{{ROOT}}}",
        "backup": f'max(day_backup_time_seconds{{env="{env}"}})',
        "since": f"max(kube_pod_start_time{{{pods}}})",
        "image": f'kube_pod_container_info{{{pods}, container="day"}}',
        "alerts": 'ALERTS{alertstate="firing"}',
        "parts": "argocd_app_info",
    }


class Prometheus:
    def __init__(self, url):
        self.url = url.rstrip("/")
        self.pool = concurrent.futures.ThreadPoolExecutor(6, thread_name_prefix="ask")

    def get(self, path, **args):
        with urllib.request.urlopen(f"{self.url}/api/v1/{path}?{urllib.parse.urlencode(args)}", timeout=4) as r:
            return json.load(r)["data"]["result"]

    def ask(self, query):
        """[(labels, value)], or None if there is no answer."""
        try:
            return [(r["metric"], float(r["value"][1])) for r in self.get("query", query=query)]
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def hours(self, env, now):
        """Requests in each of the last 24 hours: [(end, how many)], or None."""
        end = int(now) // 3600 * 3600 + 3600
        try:
            rows = self.get("query_range", step=3600, start=end - 23 * 3600, end=end,
                            query=f'sum(increase(day_requests_total{{env="{env}", route!="/health"}}[1h]))')
            values = {int(float(t)): float(v) for t, v in rows[0]["values"]} if rows else {}
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            return None
        return [(t, values.get(t, 0.0)) for t in range(end - 23 * 3600, end + 1, 3600)]

    def everything(self, env, now):
        jobs = {name: self.pool.submit(self.ask, q) for name, q in queries(env).items()}
        hours = self.pool.submit(self.hours, env, now)
        return {**{name: job.result() for name, job in jobs.items()}, "hours": hours.result()}


def one(answer):
    """The single number in an answer, or None."""
    return answer[0][1] if answer and answer[0][1] == answer[0][1] else None
