"""A very small ClickHouse client over HTTP, standard library only."""

import json
import os
import pathlib
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
SQL = ROOT / "infra" / "clickhouse"


class ClickHouseError(Exception):
    """The server answered with an error. `code` is ClickHouse's own error number."""

    def __init__(self, code, text):
        super().__init__(text.strip()[:500])
        self.code = code


def read_password():
    """Reads the password from the environment, or from the untracked .env file."""
    if "CLICKHOUSE_PASSWORD" in os.environ:
        return os.environ["CLICKHOUSE_PASSWORD"]
    for line in (ROOT / ".env").read_text().splitlines():
        name, _, value = line.partition("=")
        if name == "CLICKHOUSE_PASSWORD":
            return value
    raise SystemExit("CLICKHOUSE_PASSWORD is not set; run make m2-up")


class ClickHouse:
    def __init__(self, url="http://127.0.0.1:8123", database="networkpulse"):
        self.url = url
        self.headers = {"X-ClickHouse-User": "networkpulse", "X-ClickHouse-Key": read_password(),
                        "X-ClickHouse-Database": database}

    def run(self, sql, body=b"", **params):
        """Runs one statement. `params` fill the {name:Type} places in the SQL, so values
        are never pasted into the text."""
        options = {"query": sql, "wait_end_of_query": "1"}
        options.update({f"param_{name}": value for name, value in params.items()})
        request = urllib.request.Request(f"{self.url}/?{urllib.parse.urlencode(options)}",
                                         data=body, headers=self.headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read().decode()
        except urllib.error.HTTPError as error:
            code = int(error.headers.get("X-ClickHouse-Exception-Code", 0))
            with error:
                raise ClickHouseError(code, error.read().decode(errors="replace")) from None

    def rows(self, sql, **params):
        """Runs a SELECT and returns a list of dictionaries. Int64 values arrive as JSON
        numbers, which Python reads as exact integers."""
        text = self.run(sql.rstrip().rstrip(";") + "\nFORMAT JSONEachRow", **params)
        return [json.loads(line) for line in text.splitlines()]

    def insert(self, table, rows):
        body = "\n".join(json.dumps(row) for row in rows).encode()
        if rows:
            self.run(f"INSERT INTO {table} SETTINGS async_insert=0 FORMAT JSONEachRow", body)

    def script(self, path):
        """Runs a file of statements. They contain no semicolons inside text."""
        lines = [line.split("--")[0] for line in path.read_text().splitlines()]
        for statement in "\n".join(lines).split(";"):
            if statement.strip():
                self.run(statement)


def sql_file(name):
    return (SQL / name).read_text()
