"""Runs the real np-api and writes down every answer, for the tests in this folder.

The answers go to build/m3-responses-<test file>.jsonl. A Go test compares them with the
OpenAPI contract afterwards. The last test of each file also checks that no secret and no
SQL got out (AC17).
"""

import atexit
import http.client
import json
import os
import pathlib
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT / "infra"), str(ROOT / "tests" / "m2")]
import np  # noqa: E402
import reconcile  # noqa: E402
from clickhouse_http import ClickHouse  # noqa: E402

BUILD = ROOT / "build"
PORT = 18080   # not the usual one, so a running np-api is not disturbed
RECORD = BUILD / f"m3-responses-{pathlib.Path(sys.argv[0]).stem}.jsonl"
RECORD.unlink(missing_ok=True)
SECRETS = dict(line.split("=", 1) for line in (ROOT / ".env").read_text().splitlines() if "=" in line)
logs = []           # everything the programs wrote
record_lock = threading.Lock()   # the load test asks from several threads
MAX_WINDOWS = 1000


class Answer:
    def __init__(self, status, headers, text, seconds):
        self.status, self.headers, self.text, self.seconds = status, headers, text, seconds
        self.body = json.loads(text)
        self.code = self.body.get("code")


class Api:
    """A running np-api."""

    def __init__(self, *flags):
        env = {"PATH": os.environ["PATH"], **{name: SECRETS[name] for name in
               ("NP_API_TOKEN", "CLICKHOUSE_API_PASSWORD", "POSTGRES_API_PASSWORD")}}
        self.process = subprocess.Popen([BUILD / "np-api", "--listen", f"127.0.0.1:{PORT}", *flags],
                                        env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        atexit.register(self.process.kill)   # does nothing if it has already ended
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()
        deadline = time.monotonic() + 10
        while self.get("/healthz").status != 200:
            assert time.monotonic() < deadline

    def _read(self):
        for line in self.process.stderr:
            logs.append(line)

    def get(self, path, token=SECRETS["NP_API_TOKEN"], method="GET", body=None, **query):
        target = path + ("?" + urllib.parse.urlencode(query) if query else "")
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        for attempt in range(200):   # only until the program listens
            connection = http.client.HTTPConnection("127.0.0.1", PORT, timeout=30)
            started = time.monotonic()
            try:
                connection.request(method, target, body, headers)
                break
            except ConnectionRefusedError:
                if self.process.poll() is not None:
                    raise AssertionError("np-api ended: " + "".join(logs[-3:])) from None
                time.sleep(0.05)
        response = connection.getresponse()
        text = response.read().decode()
        connection.close()
        answer = Answer(response.status, response.headers, text, time.monotonic() - started)
        with record_lock, RECORD.open("a") as file:
            file.write(json.dumps({"method": method, "target": target, "status": response.status,
                                   "type": response.headers["Content-Type"], "body": text}) + "\n")
        return answer

    def metrics(self, dataset, start, end, window, **filters):
        """Times in microseconds or as text."""
        start, end = (t if isinstance(t, str) else reconcile.to_text(t) for t in (start, end))
        return self.get(f"/v1/datasets/{dataset}/metrics", start=start, end=end, window_us=window, **filters)

    def all_windows(self, fixture, **filters):
        """All windows of a manifest, with as many requests as needed."""
        m = fixture.manifest
        start, end, width = (reconcile.to_micros(m["window_start"]), reconcile.to_micros(m["window_end"]),
                             int(m["window_us"]))
        windows = []
        for first in range(start, end, MAX_WINDOWS * width):
            answer = self.metrics(fixture.dataset, first, min(end, first + MAX_WINDOWS * width), width, **filters)
            if answer.status != 200:
                return answer, None
            windows += answer.body["windows"]
        return answer, windows

    def nodes(self, dataset, **query):
        return self.get(f"/v1/datasets/{dataset}/nodes", **query)

    def stop(self, seconds=15):
        """SIGTERM. Returns the exit code and how long it took."""
        started = time.monotonic()
        if self.process.poll() is None:
            self.process.send_signal(signal.SIGTERM)
        code = self.process.wait(seconds)
        self.reader.join(5)
        self.process.stderr.close()
        return code, time.monotonic() - started

    def memory_mib(self):
        """The highest memory use so far, as macOS counts it."""
        text = subprocess.run(["footprint", str(self.process.pid)], capture_output=True, text=True).stdout
        peak = next(line for line in text.splitlines() if "phys_footprint_peak" in line)
        number, unit = peak.split(":")[1].split()
        return float(number) * {"KB": 1 / 1024, "MB": 1, "GB": 1024}[unit]


def registry(*args, ok=True, password=SECRETS["POSTGRES_OWNER_PASSWORD"]):
    """Runs np-registry."""
    done = subprocess.run([BUILD / "np-registry", *args], capture_output=True, text=True,
                          env={"POSTGRES_OWNER_PASSWORD": password})
    logs.append(done.stdout + done.stderr)
    if ok and done.returncode != 0:
        raise AssertionError(done.stderr)
    return done


def import_devices(*devices):
    """Each device is (node_id, region, network_domain)."""
    with tempfile.NamedTemporaryFile("w", suffix=".json") as file:
        json.dump([{"node_id": n, "display_name": f"Device {n}", "region": r, "network_domain": d,
                    "status": "active"} for n, r, d in devices], file)
        file.flush()
        registry("import", "--file", file.name)


def clear_devices():
    """The API offers no way to delete a device, so the tests do it as the owner."""
    np.compose("exec", "-T", "postgres", "psql", "-U", "postgres", "-d", "networkpulse", "-q",
               "-c", "DELETE FROM devices", capture_output=True)


def start_all(seconds=90):
    """Starts what is stopped and waits until all three are healthy. A container that was
    frozen counts as unhealthy for a few seconds, and Compose then gives up at once."""
    deadline = time.monotonic() + seconds
    while True:
        try:
            np.compose("--profile", "m3", "up", "--detach", "--wait", capture_output=True)
            return
        except subprocess.CalledProcessError:
            if time.monotonic() > deadline:
                raise
            time.sleep(1)


class Paused:
    """Freezes a container: it accepts connections but does not answer."""

    def __init__(self, service):
        self.service = service

    def __enter__(self):
        np.compose("--profile", "m3", "pause", self.service, capture_output=True)

    def __exit__(self, *_):
        np.compose("--profile", "m3", "unpause", self.service, capture_output=True)


def as_api_user():
    """ClickHouse with the rights and the limits of np-api."""
    db = ClickHouse()
    db.headers = {**db.headers, "X-ClickHouse-User": "np_api", "X-ClickHouse-Key": SECRETS["CLICKHOUSE_API_PASSWORD"]}
    return db


def check_leaks():
    """AC17, over everything that this file's tests have produced."""
    answers = [json.loads(line)["body"] for line in RECORD.read_text().splitlines()]
    text = "\n".join(logs + answers)
    assert '"msg":"request"' in text, "the logs were not collected"
    for name, secret in SECRETS.items():
        assert secret not in text, f"{name} got out"
    for pattern in (r"SELECT\b", r"INSERT INTO", r"\bFROM \w", r"postgres://", r"param_", r"throwIf"):
        found = re.search(pattern, text)
        assert not found, f"SQL or an address got out: {text[max(0, found.start() - 80):found.end() + 80]}"
