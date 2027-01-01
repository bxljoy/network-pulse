"""Starts, prepares, resets and measures the local containers.

Usage: np.py up | up-m3 | setup | reset | usage | down
`up` starts what M2 needs. Only `up-m3` starts PostgreSQL.
Only containers and volumes of the Compose project "networkpulse" are ever touched.
"""

import json
import os
import re
import secrets
import subprocess
import sys
import time

from clickhouse_http import ROOT, SQL, ClickHouse

COMPOSE = ["docker", "compose", "--project-directory", str(ROOT / "infra"),
           "--env-file", str(ROOT / ".env"), "-f", str(ROOT / "infra" / "compose.yaml")]

TOPIC = "telemetry.raw.v1"
GROUP = "np-ingest"
TOPIC_SETTINGS = ["message.timestamp.type=LogAppendTime", "retention.ms=604800000",
                  "retention.bytes=536870912", "segment.bytes=134217728", "cleanup.policy=delete"]
MAX_VOLUME_KIB = 5 * 1024 * 1024
POSTGRES_VOLUME = "networkpulse_postgres-data"

# Compose checks every variable in its file, also for services that it does not start. So
# all of these must exist before any Compose command, even if only M2 is used.
SECRETS = ["CLICKHOUSE_PASSWORD", "CLICKHOUSE_API_PASSWORD", "POSTGRES_PASSWORD",
           "POSTGRES_OWNER_PASSWORD", "POSTGRES_API_PASSWORD", "NP_API_TOKEN"]


def compose(*args, **options):
    complete_env()
    return subprocess.run([*COMPOSE, *args], check=True, text=True, **options)


def complete_env(path=ROOT / ".env"):
    """Adds the secrets that .env does not have yet. Existing lines keep their bytes.

    The new text goes to a second file, readable only by the owner, which then takes the
    place of the first in one step. A crash leaves either the old file or the new one.
    """
    old = path.read_bytes() if path.exists() else b""
    present = {line.split(b"=", 1)[0].decode() for line in old.splitlines() if b"=" in line}
    missing = [name for name in SECRETS if name not in present]
    if not missing:
        return
    text = old + (b"\n" if old and not old.endswith(b"\n") else b"")
    text += b"".join(f"{name}={secrets.token_hex(24)}\n".encode() for name in missing)
    temporary = path.with_name(f"{path.name}.{os.getpid()}.new")
    with os.fdopen(os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as file:
        file.write(text)
    os.replace(temporary, path)


def up():
    compose("up", "--detach", "--wait")


def up_m3():
    compose("--profile", "m3", "up", "--detach", "--wait")


def kafka_tool(name, *args):
    """Runs one of Kafka's own command line tools inside the container."""
    complete_env()
    command = [*COMPOSE, "exec", "-T", "-e", "KAFKA_HEAP_OPTS=-Xmx128m", "kafka",
               f"/opt/kafka/bin/{name}.sh", "--bootstrap-server", "127.0.0.1:9092", *args]
    done = subprocess.run(command, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return done.returncode, done.stdout.strip()


def must(result):
    code, output = result
    if code != 0:
        sys.exit(f"Kafka tool failed: {output}")
    return output


def setup():
    """Creates the topic and the tables if they do not exist. Changes nothing otherwise."""
    settings = [item for setting in TOPIC_SETTINGS for item in ("--config", setting)]
    must(kafka_tool("kafka-topics", "--create", "--if-not-exists", "--topic", TOPIC,
                    "--partitions", "3", "--replication-factor", "1", *settings))
    ClickHouse().script(SQL / "schema.sql")


def reset():
    """Deletes the consumer group, the topic and both tables, then creates them again.

    They belong together: a new topic starts again at offset 0, and old rows or old
    committed offsets would then describe different messages. The group goes first, because
    Kafka refuses that while a consumer is running, and then nothing else is touched.
    """
    code, output = kafka_tool("kafka-consumer-groups", "--delete", "--group", GROUP)
    if code != 0 or "failed" in output:
        if "GroupIdNotFoundException" not in output:
            sys.exit(f"nothing was reset. Is a consumer still running?\n{output}")
    must(kafka_tool("kafka-topics", "--delete", "--if-exists", "--topic", TOPIC))
    db = ClickHouse()
    for table in ("observations", "rejects"):
        db.run(f"DROP TABLE IF EXISTS {table} SYNC")
    setup()
    print("reset: group, topic and tables are new")


def usage():
    """Shows memory and disk use. Fails if all volumes together are over 5 GiB."""
    compose("stats", "--no-stream", "--format", "table {{.Name}}\t{{.MemUsage}}\t{{.CPUPerc}}")
    usage_check()


def usage_check():
    """The fault and load tests call this before they start."""
    total = 0
    for service, path in (("kafka", "/var/lib/kafka/data"), ("clickhouse", "/var/lib/clickhouse")):
        done = measured(lambda: compose("exec", "-T", service, "du", "-sk", path, stdout=subprocess.PIPE))
        size = int(done.stdout.split()[0])
        total += size
        print(f"{service} volume: {size / 1024:.0f} MiB")
    size = postgres_volume_kib()
    total += size
    print(f"postgres volume: {size / 1024:.0f} MiB")
    if total > MAX_VOLUME_KIB:
        sys.exit("the volumes are over 5 GiB; stop and look before continuing")


def measured(command, pause=1):
    """Runs a measurement, at most three times. `du` fails when a file disappears while it is
    counting, and `docker system df` when another project removes a container (XIA-163)."""
    for _ in range(2):
        try:
            return command()
        except subprocess.CalledProcessError:
            time.sleep(pause)
    return command()


def postgres_volume_kib():
    """Asks Docker and not the container, because M2 works without a running PostgreSQL."""
    done = measured(lambda: subprocess.run(
        ["docker", "system", "df", "-v", "--format", "{{json .Volumes}}"],
        check=True, text=True, stdout=subprocess.PIPE))
    sizes = {volume["Name"]: volume["Size"] for volume in json.loads(done.stdout) or []}
    return to_kib(sizes.get(POSTGRES_VOLUME, "0B"))


def to_kib(text):
    """Docker writes sizes like 48.5MB, with powers of 1000."""
    match = re.fullmatch(r"([0-9.]+)(B|kB|MB|GB|TB)", text)
    if match is None:
        sys.exit(f"Docker gave no usable volume size: {text!r}")
    return float(match[1]) * 1000 ** ["B", "kB", "MB", "GB", "TB"].index(match[2]) / 1024


def down():
    """Stops and removes the containers, PostgreSQL included. The data volumes stay."""
    compose("--profile", "m3", "down")


COMMANDS = {"up": up, "up-m3": up_m3, "setup": setup, "reset": reset, "usage": usage, "down": down}

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in COMMANDS:
        sys.exit(__doc__)
    COMMANDS[sys.argv[1]]()
