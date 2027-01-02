"""The exercise of M5: something breaks, and you find out what with the dashboards alone.

First start everything as in docs/runbooks/m5-operations.md, section 1. Then:

    python3.14 tests/m5/mystery.py           sends a small file every 5 seconds, and after one
                                             to two minutes breaks one thing. Ctrl-C ends the sending.
    python3.14 tests/m5/mystery.py --reveal  says what it was. Write your report first.

It changes no data and deletes nothing. It does not repair anything: that is your part.
"""

import json
import random
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ANSWER = ROOT / "build/mystery.json"
GOLDEN = ROOT / "tests/fixtures/golden/golden-gen-v2"
COMPOSE = ["docker", "compose", "-p", "networkpulse"]
FAULTS = {
    "np-ingest was killed": ["pkill", "-KILL", "-x", "np-ingest"],
    "np-ingest was frozen (kill -STOP)": ["pkill", "-STOP", "-x", "np-ingest"],
    "np-api was killed": ["pkill", "-KILL", "-x", "np-api"],
    "ClickHouse was stopped": [*COMPOSE, "stop", "clickhouse"],
    "ClickHouse was frozen (pause)": [*COMPOSE, "pause", "clickhouse"],
    "Kafka was stopped": [*COMPOSE, "stop", "kafka"],
    "Kafka was frozen (pause)": [*COMPOSE, "pause", "kafka"],
    "PostgreSQL was stopped": [*COMPOSE, "stop", "postgres"],
}


def main():
    if sys.argv[1:] == ["--reveal"]:
        print(ANSWER.read_text() if ANSWER.exists() else "Nothing was broken yet.")
        return
    for name in ("np-ingest", "np-api"):
        if subprocess.run(["pgrep", "-x", name], capture_output=True).returncode:
            sys.exit(f"{name} is not running. See section 1 of the runbook.")
    ANSWER.unlink(missing_ok=True)
    dataset = json.loads(GOLDEN.with_suffix(".manifest.json").read_text())["dataset_id"]
    reports = ROOT / "build/mystery"
    reports.mkdir(exist_ok=True)
    breaks_at = time.monotonic() + random.uniform(60, 120)
    print(f"Sending. Reports of each file: {reports}")
    while True:
        run = datetime.now(timezone.utc).strftime("mystery-%H%M%S")
        subprocess.Popen([ROOT / "build/np-produce", "--input", GOLDEN.with_suffix(".jsonl"), "--dataset-id", dataset,
                          "--run-id", run, "--brokers", "127.0.0.1:9092", "--report", reports / f"{run}.json"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if not ANSWER.exists() and time.monotonic() > breaks_at:
            what, command = random.choice(list(FAULTS.items()))
            done = subprocess.run(command, capture_output=True, text=True)
            if done.returncode:
                sys.exit(f"Could not break anything: {done.stderr}")
            ANSWER.write_text(json.dumps({"what": what, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}) + "\n")
            print("Something is broken now. Good luck.")
        time.sleep(5)


if __name__ == "__main__":
    signal.signal(signal.SIGINT, lambda *_: sys.exit(0))
    main()
