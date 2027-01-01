"""Starts, prepares, resets and measures the local M2 containers.

Usage: np.py up | setup | reset | usage | down
Only containers and volumes of the Compose project "networkpulse" are ever touched.
"""

import os
import secrets
import subprocess
import sys

from clickhouse_http import ROOT, SQL, ClickHouse

COMPOSE = ["docker", "compose", "--project-directory", str(ROOT / "infra"),
           "--env-file", str(ROOT / ".env"), "-f", str(ROOT / "infra" / "compose.yaml")]

TOPIC = "telemetry.raw.v1"
GROUP = "np-ingest"
TOPIC_SETTINGS = ["message.timestamp.type=LogAppendTime", "retention.ms=604800000",
                  "retention.bytes=536870912", "segment.bytes=134217728", "cleanup.policy=delete"]
MAX_VOLUME_KIB = 5 * 1024 * 1024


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


def kafka_tool(name, *args):
    """Runs one of Kafka's own command line tools inside the container."""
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
    """Shows memory and disk use. Fails if both volumes together are over 5 GiB."""
    compose("stats", "--no-stream", "--format", "table {{.Name}}\t{{.MemUsage}}\t{{.CPUPerc}}")
    usage_check()


def usage_check():
    """The fault and load tests call this before they start."""
    total = 0
    for service, path in (("kafka", "/var/lib/kafka/data"), ("clickhouse", "/var/lib/clickhouse")):
        size = int(compose("exec", "-T", service, "du", "-sk", path, stdout=subprocess.PIPE).stdout.split()[0])
        total += size
        print(f"{service} volume: {size / 1024:.0f} MiB")
    if total > MAX_VOLUME_KIB:
        sys.exit("the volumes are over 5 GiB; stop and look before continuing")


def down():
    """Stops and removes the containers. The data volumes stay."""
    compose("down")


COMMANDS = {"up": up, "setup": setup, "reset": reset, "usage": usage, "down": down}

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in COMMANDS:
        sys.exit(__doc__)
    COMMANDS[sys.argv[1]]()
