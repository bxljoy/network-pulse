"""Helpers for the M5 tests: read metrics, ask Prometheus, start the observability containers."""

import http.client
import json
import os
import pathlib
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT / "infra"), str(ROOT / "tests" / "m2"), str(ROOT / "tests" / "m3")]

OBS = ROOT / "infra" / "observability"
COMPOSE = ["docker", "compose", "-f", str(OBS / "compose.yaml")]
IMAGES = dict(re.findall(r"image: ((?:prom|grafana)/\w+)(\S+)", (OBS / "compose.yaml").read_text()))
PROMETHEUS = "http://127.0.0.1:9090"
GRAFANA = "http://127.0.0.1:3300"
SERIES = re.compile(r'^(\w+)(?:\{(.*)\})? (\S+)$')
LABEL = re.compile(r'(\w+)="([^"]*)"')


def compose(*args, **options):
    return subprocess.run([*COMPOSE, *args], check=True, text=True, **options)


def up():
    compose("up", "--detach", "--wait", capture_output=True)


def scrape(port, timeout=10):
    """The metrics text of a program on this machine."""
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    connection.request("GET", "/metrics")
    response = connection.getresponse()
    text = response.read().decode()
    connection.close()
    assert response.status == 200, text
    return Metrics(text)


class Metrics:
    """One scrape. A series that does not exist is None and never 0."""

    def __init__(self, text):
        self.text, self.series = text, {}
        for line in text.splitlines():
            if not line.startswith("#"):
                name, labels, value = SERIES.match(line).groups()
                key = (name, frozenset(LABEL.findall(labels or "")))
                assert key not in self.series, f"twice: {line}"
                self.series[key] = float(value)

    def get(self, name, **labels):
        return self.series.get((name, frozenset(labels.items())))

    def all(self, name):
        """{label values: value}, for a metric with one label."""
        return {next(iter(labels))[1]: value for (n, labels), value in self.series.items() if n == name}

    def sum(self, name):
        return sum(value for (n, _), value in self.series.items() if n == name)

    def own(self):
        return [key for key in self.series if key[0].startswith("np_")]


def ask(path, base=PROMETHEUS, **params):
    url = f"{base}{path}" + ("?" + urllib.parse.urlencode(params) if params else "")
    try:
        with urllib.request.urlopen(url, timeout=10) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        with error:
            raise AssertionError(f"{path} {params}: {error.code} {error.read().decode()[:300]}") from None


def query(expression, at=None):
    """A list of (labels, value). Empty means that Prometheus knows nothing."""
    answer = ask("/api/v1/query", query=expression, **({"time": at} if at else {}))
    return [(row["metric"], float(row["value"][1])) for row in answer["data"]["result"]]


def value(expression, at=None):
    """The only value, or None if there is none."""
    rows = query(expression, at)
    assert len(rows) < 2, f"{expression}: {rows}"
    return rows[0][1] if rows else None


def firing():
    return {labels["alertname"] for labels, _ in query('ALERTS{alertstate="firing"}')}


def wait_until(what, condition, seconds=60, pause=0.25):
    """Returns how long it took."""
    started = time.monotonic()
    while not condition():
        if time.monotonic() - started > seconds:
            raise AssertionError(f"never happened within {seconds} s: {what}")
        time.sleep(pause)
    return time.monotonic() - started


def secrets():
    return dict(line.split("=", 1) for line in (ROOT / ".env").read_text().splitlines() if "=" in line)


def dashboard_queries():
    """(file, panel title, expression) for every query of both dashboards."""
    for path in sorted((OBS / "dashboards").glob("*.json")):
        for panel in json.loads(path.read_text())["panels"]:
            for target in panel.get("targets", []):
                yield path.name, panel["title"], target["expr"]


def image(name):
    return name + IMAGES[name]


def blocked_log():
    """A pipe that is almost full and that nobody reads. Returns (reader, writer)."""
    import fcntl
    reader, writer = os.pipe()
    flags = fcntl.fcntl(writer, fcntl.F_GETFL)
    fcntl.fcntl(writer, fcntl.F_SETFL, flags | os.O_NONBLOCK)
    try:
        while True:
            os.write(writer, b"x" * 512)
    except BlockingIOError:
        fcntl.fcntl(writer, fcntl.F_SETFL, flags)
    os.read(reader, 4096)   # room for the first few lines only
    return reader, writer
