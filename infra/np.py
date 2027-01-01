"""Starts, prepares, resets and measures the local M2 containers.

Usage: np.py up | setup | down
Only containers and volumes of the Compose project "networkpulse" are ever touched.
"""

import os
import secrets
import subprocess
import sys

from clickhouse_http import ROOT, SQL, ClickHouse

COMPOSE = ["docker", "compose", "--project-directory", str(ROOT / "infra"),
           "--env-file", str(ROOT / ".env"), "-f", str(ROOT / "infra" / "compose.yaml")]


def compose(*args, **options):
    return subprocess.run([*COMPOSE, *args], check=True, text=True, **options)


def create_env():
    """Creates .env with a random password, readable only by the owner. Never replaces it."""
    try:
        handle = os.open(ROOT / ".env", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return
    with os.fdopen(handle, "w") as file:
        file.write(f"CLICKHOUSE_PASSWORD={secrets.token_hex(24)}\n")


def up():
    create_env()
    compose("up", "--detach", "--wait")


def setup():
    ClickHouse().script(SQL / "schema.sql")


def down():
    """Stops and removes the containers. The data volumes stay."""
    compose("down")


COMMANDS = {"up": up, "setup": setup, "down": down}

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in COMMANDS:
        sys.exit(__doc__)
    COMMANDS[sys.argv[1]]()
