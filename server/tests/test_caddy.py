"""What the web server in front of Day writes down. Needs Docker; CI has it."""
import json
import pathlib
import re
import shutil
import subprocess
import time
import uuid

import pytest

DEPLOY = pathlib.Path(__file__).parents[1] / "deploy"
IMAGE = "caddy:2.11.9"
pytestmark = pytest.mark.skipif(not shutil.which("docker"), reason="no Docker")

# Port 9 never answers. Port 82 promises 99 bytes, sends 3 and hangs up.
OTHERS = """
http://other.test {
	log
	reverse_proxy 127.0.0.1:9
}
"""


def day_site(host, to):
    """The site `day domain` writes, with its own words."""
    text = (DEPLOY / "day").read_text()
    site = re.search(r"<<SITE\n(.*?)\nSITE\n", text, re.S).group(1)
    return site.replace("$h", f"http://{host}").replace("$to", to).replace("$s", host.split(".")[0])


def run(*args, **kw):
    return subprocess.run(args, capture_output=True, text=True, **kw)


@pytest.fixture(scope="module")
def lines(tmp_path_factory):
    """Every line Caddy logged after a dead upstream and a broken answer, for Day and for a neighbour."""
    conf = tmp_path_factory.mktemp("caddy") / "Caddyfile"
    conf.write_text((DEPLOY / "caddy-logs").read_text() + OTHERS
                    + day_site("day-api.test", "127.0.0.1:9") + "\n"
                    + day_site("day-api-staging.test", "127.0.0.1:82") + "\n")
    conf.chmod(0o644)
    name = f"day-caddy-{uuid.uuid4().hex[:8]}"
    made = run("docker", "run", "-d", "--rm", "--name", name, "-v", f"{conf}:/etc/caddy/Caddyfile:ro", IMAGE)
    assert made.returncode == 0, made.stderr
    try:
        for _ in range(60):
            if run("docker", "exec", name, "wget", "-qO-", "http://127.0.0.1:2019/config/").returncode == 0:
                break
            time.sleep(0.5)
        else:
            pytest.fail(run("docker", "logs", name).stderr)
        run("docker", "exec", "-d", name, "sh", "-c",
            r"printf 'HTTP/1.1 200 OK\r\nContent-Length: 99\r\n\r\nabc' | nc -l -p 82")
        time.sleep(1)
        for host in ("other.test", "day-api.test", "day-api-staging.test"):
            run("docker", "exec", name, "wget", "-qO-", "-T", "5", "--header", f"Host: {host}",
                "--header", "X-Forwarded-For: 203.0.113.7", "http://127.0.0.1/auth/callback?code=once-only&state=s3cr3t")
        time.sleep(1)
        out = run("docker", "logs", name)
        return [json.loads(x) for x in (out.stdout + out.stderr).splitlines() if x.startswith("{")]
    finally:
        run("docker", "rm", "-f", name)


def test_no_address_or_code_of_a_day_visitor_is_logged(lines):
    ours = [x for x in lines if "day-api" in json.dumps(x)]
    for x in ours:
        assert not re.search(r"remote_ip|client_ip|203\.0\.113\.7|once-only|s3cr3t", json.dumps(x)), x


def test_errors_are_still_logged(lines):
    assert any(x.get("logger") == "http.log.error.day" and x.get("status") == 502 for x in lines)
    assert any("reverse_proxy" in x.get("logger", "") for x in lines), "the broken answer left no trace"


def test_the_neighbours_log_as_before(lines):
    theirs = [x for x in lines if x.get("request", {}).get("host") == "other.test"]
    assert {x["logger"] for x in theirs} == {"http.log.access", "http.log.error"}
    assert all(x["request"]["remote_ip"] for x in theirs)
