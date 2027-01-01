"""The local setup: M2 must work without PostgreSQL (AC18), and ports are local (AC20).

It stops and starts the containers several times and resets the topic and the ClickHouse
tables. PostgreSQL's data stays.
"""

import json
import pathlib
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "infra"))
import np  # noqa: E402


def make(target):
    done = subprocess.run(["make", "-s", target], cwd=ROOT, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if done.returncode != 0:
        raise AssertionError(f"make {target} failed:\n{done.stdout[-1500:]}")
    return done.stdout


def running():
    done = np.compose("--profile", "m3", "ps", "--services", "--status", "running", stdout=subprocess.PIPE)
    return set(done.stdout.split())


class Environment(unittest.TestCase):
    def test_complete_env(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / ".env"
            for old in (b"CLICKHOUSE_PASSWORD=old\n", b"# mine\nCLICKHOUSE_PASSWORD=old\nOTHER=x", b""):
                path.write_bytes(old)
                path.chmod(0o600)
                np.complete_env(path)
                new = path.read_bytes()
                self.assertTrue(new.startswith(old))
                lines = new.decode().splitlines()
                for name in np.SECRETS:
                    self.assertEqual(sum(line.startswith(name + "=") for line in lines), 1, name)
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
                np.complete_env(path)
                self.assertEqual(path.read_bytes(), new, "a complete file must not change")
            self.assertEqual([p.name for p in pathlib.Path(folder).iterdir()], [".env"])

    def test_volume_sizes(self):
        self.assertEqual(np.to_kib("0B"), 0)
        self.assertEqual(np.to_kib("2.048kB"), 2)
        self.assertEqual(np.to_kib("1.5GB"), 1.5e9 / 1024)
        with self.assertRaises(SystemExit):
            np.to_kib("N/A")

    def test_a_volume_that_does_not_exist_counts_as_zero(self):
        """The state before PostgreSQL's first start, without deleting its real volume."""
        with mock.patch.object(np, "POSTGRES_VOLUME", "networkpulse_never-created"):
            self.assertEqual(np.postgres_volume_kib(), 0)


class Ports(unittest.TestCase):
    def test_every_port_is_local(self):
        """Reads the configuration that Compose really uses, with all profiles."""
        done = np.compose("--profile", "m3", "config", "--format", "json", stdout=subprocess.PIPE)
        ports = {}
        for name, service in json.loads(done.stdout)["services"].items():
            for port in service.get("ports", []):
                self.assertEqual(port.get("host_ip"), "127.0.0.1", f"{name} {port}")
                ports[name] = port["published"]
        self.assertEqual(ports, {"clickhouse": "8123", "kafka": "9092", "postgres": "5432"})


class M2Commands(unittest.TestCase):
    """m2-up, m2-usage, m2-reset and m2-down in each state of PostgreSQL."""

    def commands(self, postgres_runs):
        make("m2-up")
        self.assertEqual(running(), {"kafka", "clickhouse"} | ({"postgres"} if postgres_runs else set()))
        self.assertIn("postgres volume:", make("m2-usage"))
        make("m2-reset")
        make("m2-down")
        self.assertEqual(running(), set())

    def test_without_a_container_then_running_then_stopped(self):
        make("m2-down")
        with self.subTest("no PostgreSQL container, and .env has one line"):
            path, saved = ROOT / ".env", (ROOT / ".env").read_bytes()
            first = next(line for line in saved.splitlines(True) if line.startswith(b"CLICKHOUSE_PASSWORD="))
            try:
                path.write_bytes(first)
                self.commands(postgres_runs=False)
                self.assertTrue(path.read_bytes().startswith(first))
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            finally:
                path.write_bytes(saved)
        with self.subTest("running"):
            make("m3-up")
            self.commands(postgres_runs=True)
        with self.subTest("stopped"):
            make("m3-up")
            np.compose("--profile", "m3", "stop", "postgres", capture_output=True)
            self.commands(postgres_runs=False)
        make("m3-up")   # leave everything ready for the other tests


if __name__ == "__main__":
    unittest.main(verbosity=2)
