#!/usr/bin/env python3
"""Independent clean-room reference generator (np-gen-v1) for NetworkPulse M1.

Implements Spec §1, §2, §3, §4 and the strict CLI contract from Brief §7.5,
excluding --base-now (which belongs to Go's np-gen CLI). Uses Python standard
library only.

Publication scope (GA08): this reference generator assumes callers supply fresh,
non-existent --out-input and --out-manifest paths (the harness and recipe
builders always create fresh temporary directories via tempfile.mkdtemp). It
writes temp files in the target directories and moves them into place with
os.replace. Production Go np-gen's no-overwrite, collision-rejection, and
publication-cleanup contract is verified at Gate B and is intentionally not
implemented here.
"""

from __future__ import annotations

import hashlib
import os
import re
import sys
import tempfile
from typing import NoReturn

EVENT_TIME_MIN_US = 946684800_000_000       # 2000-01-01T00:00:00.000000Z
EVENT_TIME_MAX_US = 4102444799_999_999      # 2099-12-31T23:59:59.999999Z
ANALYTICAL_MIN_US = 946598400_000_000       # 1999-12-31T00:00:00.000000Z
ANALYTICAL_MAX_US = 4102531200_000_000      # 2100-01-02T00:00:00.000000Z

I64_MAX = 9_223_372_036_854_775_807
MAX_COUNT = 100_000
MAX_INTERVAL_US = 86_400_000_000
MAX_WINDOWS = 100_000

IDENT_RE = re.compile(rb"^[A-Za-z0-9_-]{1,64}$")
UINT_RE = re.compile(rb"^(0|[1-9][0-9]*)$")
TS_RE = re.compile(rb"^([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})\.([0-9]{6})Z$")

REQUIRED_FLAGS = (
    "--dataset-id",
    "--seed",
    "--base-time",
    "--node-count",
    "--observations-per-node",
    "--interval-us",
    "--region",
    "--network-domain",
    "--window-us",
    "--window-start",
    "--window-end",
    "--out-input",
    "--out-manifest",
)
REQUIRED_FLAG_SET = frozenset(REQUIRED_FLAGS)

_DAYS_IN_MONTH = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


def fail(message: str) -> NoReturn:
    """Write a sanitized message to stderr and exit 4."""
    try:
        sys.stderr.buffer.write(f"error: {message}\n".encode("ascii"))
        sys.stderr.buffer.flush()
    except OSError:
        pass
    raise SystemExit(4)


def is_leap_year(year: int) -> bool:
    return (year % 4 == 0 and year % 100 != 0) or (year % 400 == 0)


def days_from_civil(year: int, month: int, day: int) -> int:
    """Howard Hinnant's civil-from/to-days algorithm (days since 1970-01-01)."""
    y = year - (1 if month <= 2 else 0)
    era = y // 400
    yoe = y - era * 400
    doy = (153 * (month + (-3 if month > 2 else 9)) + 2) // 5 + day - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - 719468


def civil_from_days(z: int) -> tuple[int, int, int]:
    """Convert days since 1970-01-01 to (year, month, day)."""
    z = z + 719468
    era = z // 146097
    doe = z - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    y = yoe + era * 400
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    d = doy - (153 * mp + 2) // 5 + 1
    m = mp + (3 if mp < 10 else -9)
    return (y + (1 if m <= 2 else 0), m, d)


def parse_timestamp_us(raw: bytes) -> int:
    """Parse exact YYYY-MM-DDTHH:MM:SS.ffffffZ to signed integer microseconds since epoch."""
    m = TS_RE.match(raw)
    if m is None:
        fail("invalid timestamp format")
    year = int(m.group(1))
    month = int(m.group(2))
    day = int(m.group(3))
    hour = int(m.group(4))
    minute = int(m.group(5))
    second = int(m.group(6))
    usec = int(m.group(7))
    if month < 1 or month > 12:
        fail("invalid timestamp month")
    dim = _DAYS_IN_MONTH[month - 1]
    if month == 2 and is_leap_year(year):
        dim = 29
    if day < 1 or day > dim:
        fail("invalid timestamp day")
    if hour > 23 or minute > 59 or second > 59:
        fail("invalid timestamp time component")
    days = days_from_civil(year, month, day)
    return ((days * 86_400) + hour * 3600 + minute * 60 + second) * 1_000_000 + usec


def format_timestamp_us(epoch_us: int) -> str:
    """Format integer microseconds since Unix epoch as YYYY-MM-DDTHH:MM:SS.ffffffZ."""
    total_sec, usec = divmod(epoch_us, 1_000_000)
    days, rem_sec = divmod(total_sec, 86_400)
    hour, rem_sec = divmod(rem_sec, 3600)
    minute, second = divmod(rem_sec, 60)
    year, month, day = civil_from_days(days)
    return f"{year:04d}-{month:02d}-{day:02d}T{hour:02d}:{minute:02d}:{second:02d}.{usec:06d}Z"


def parse_uint(raw: bytes, low: int, high: int, label: str) -> int:
    """Parse canonical decimal unsigned integer strictly within [low, high]."""
    if UINT_RE.match(raw) is None:
        fail(f"invalid integer for {label}")
    # Guard Python's 4300-digit int() limit before conversion.
    max_digits = len(str(high))
    if len(raw) > max_digits:
        fail(f"integer out of range for {label}")
    val = int(raw)
    if val < low or val > high:
        fail(f"integer out of range for {label}")
    return val


def parse_ident(raw: bytes, label: str) -> str:
    if IDENT_RE.match(raw) is None:
        fail(f"invalid identifier for {label}")
    return raw.decode("ascii")


def parse_args(argv: list[str]) -> dict[str, str]:
    """Strict --flag value parser per Brief §7.5."""
    parsed: dict[str, str] = {}
    i = 0
    n = len(argv)
    while i < n:
        tok = argv[i]
        if tok not in REQUIRED_FLAG_SET:
            fail("unknown or invalid argument")
        if tok in parsed:
            fail("duplicate argument")
        if i + 1 >= n:
            fail("missing argument value")
        parsed[tok] = argv[i + 1]
        i += 2
    if len(parsed) != len(REQUIRED_FLAGS):
        fail("missing required argument")
    return parsed


def h_u64(seed_str: str, node_id: str, seq_str: str, field: str) -> int:
    preimage = f"np-gen-v1|{seed_str}|{node_id}|{seq_str}|{field}".encode("ascii")
    digest = hashlib.sha256(preimage).digest()
    return int.from_bytes(digest[:8], "big", signed=False)


def generate_values(seed_str: str, node_id: str, seq_str: str) -> tuple[int, int, int, int | None]:
    bytes_delta = h_u64(seed_str, node_id, seq_str, "bytes_delta") % 1_000_000
    packets_sent = h_u64(seed_str, node_id, seq_str, "packets_sent") % 1_000
    packets_lost = h_u64(seed_str, node_id, seq_str, "packets_lost") % (packets_sent + 1)
    presence = h_u64(seed_str, node_id, seq_str, "latency_presence") % 5
    if presence == 0:
        latency_us: int | None = None
    else:
        latency_us = h_u64(seed_str, node_id, seq_str, "latency_value") % 1_000_001
    return bytes_delta, packets_sent, packets_lost, latency_us


def event_id_hex(dataset_id: str, node_id: str, seq_str: str) -> str:
    preimage = f"np-id-v1|{dataset_id}|{node_id}|interval-v1|{seq_str}".encode("ascii")
    return hashlib.sha256(preimage).hexdigest()


def payload_hash_hex(
    dataset_id: str,
    node_id: str,
    seq_str: str,
    eid: str,
    observed_at: str,
    interval_us_str: str,
    region: str,
    network_domain: str,
    bytes_delta: int,
    packets_sent: int,
    packets_lost: int,
    lat_str: str,
) -> str:
    preimage = (
        f"np-payload-v1|1|{dataset_id}|{node_id}|interval-v1|{seq_str}|{eid}|"
        f"{observed_at}|{interval_us_str}|{region}|{network_domain}|"
        f"{bytes_delta}|{packets_sent}|{packets_lost}|{lat_str}"
    ).encode("ascii")
    return hashlib.sha256(preimage).hexdigest()


def format_event_line_bytes(
    dataset_id: str,
    node_id: str,
    seq_str: str,
    eid: str,
    observed_at: str,
    interval_us_str: str,
    region: str,
    network_domain: str,
    bytes_delta: int,
    packets_sent: int,
    packets_lost: int,
    lat_str: str,
) -> bytes:
    # All identifiers, timestamps, hashes, and decimal values are safe ASCII
    # with no quotes, backslashes, or control characters (Spec §1, §2).
    return (
        f'{{"schema_version":1,"dataset_id":"{dataset_id}","node_id":"{node_id}",'
        f'"stream_id":"interval-v1","source_seq":{seq_str},"event_id":"{eid}",'
        f'"observed_at":"{observed_at}","interval_us":{interval_us_str},'
        f'"region":"{region}","network_domain":"{network_domain}",'
        f'"bytes_delta":{bytes_delta},"packets_sent":{packets_sent},'
        f'"packets_lost":{packets_lost},"latency_us":{lat_str}}}'
    ).encode("ascii")


def safe_unlink(path: str | None) -> None:
    if path is None:
        return
    try:
        os.unlink(path)
    except OSError:
        pass


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    args = parse_args(argv)

    try:
        dataset_id = parse_ident(args["--dataset-id"].encode("ascii"), "dataset-id")
        region = parse_ident(args["--region"].encode("ascii"), "region")
        network_domain = parse_ident(args["--network-domain"].encode("ascii"), "network-domain")
        base_time_bytes = args["--base-time"].encode("ascii")
        win_start_bytes = args["--window-start"].encode("ascii")
        win_end_bytes = args["--window-end"].encode("ascii")
        seed_bytes = args["--seed"].encode("ascii")
        node_count_bytes = args["--node-count"].encode("ascii")
        obs_count_bytes = args["--observations-per-node"].encode("ascii")
        interval_bytes = args["--interval-us"].encode("ascii")
        win_us_bytes = args["--window-us"].encode("ascii")
    except UnicodeEncodeError:
        fail("non-ASCII argument value")

    seed = parse_uint(seed_bytes, 0, I64_MAX, "seed")
    node_count = parse_uint(node_count_bytes, 1, MAX_COUNT, "node-count")
    obs_per_node = parse_uint(obs_count_bytes, 1, MAX_COUNT, "observations-per-node")
    if node_count * obs_per_node > MAX_COUNT:
        fail("total observation count exceeds limit")
    interval_us = parse_uint(interval_bytes, 1, MAX_INTERVAL_US, "interval-us")
    window_us = parse_uint(win_us_bytes, 1, MAX_INTERVAL_US, "window-us")

    base_time_us = parse_timestamp_us(base_time_bytes)
    if base_time_us < EVENT_TIME_MIN_US or base_time_us > EVENT_TIME_MAX_US:
        fail("base-time outside event domain")

    window_start_us = parse_timestamp_us(win_start_bytes)
    window_end_us = parse_timestamp_us(win_end_bytes)
    if (
        window_start_us < ANALYTICAL_MIN_US
        or window_start_us > ANALYTICAL_MAX_US
        or window_end_us < ANALYTICAL_MIN_US
        or window_end_us > ANALYTICAL_MAX_US
    ):
        fail("window boundary outside analytical domain")
    if window_start_us >= window_end_us:
        fail("window-start must be before window-end")
    if (window_start_us % window_us) != 0 or (window_end_us % window_us) != 0:
        fail("window boundary not aligned to window-us")
    window_count = (window_end_us - window_start_us) // window_us
    if window_count < 1 or window_count > MAX_WINDOWS:
        fail("window count exceeds limit")

    # Pre-validate all generated timestamps before creating any output file.
    obs_timestamps: list[str] = []
    for seq in range(obs_per_node):
        interval_start_us = base_time_us + seq * interval_us
        observed_at_us = base_time_us + (seq + 1) * interval_us
        if observed_at_us > I64_MAX:
            fail("observed_at overflow")
        if interval_start_us < EVENT_TIME_MIN_US or interval_start_us > EVENT_TIME_MAX_US:
            fail("interval start outside event domain")
        if observed_at_us < EVENT_TIME_MIN_US or observed_at_us > EVENT_TIME_MAX_US:
            fail("observed_at outside event domain")
        if interval_start_us < window_start_us or interval_start_us >= window_end_us:
            fail("interval start outside window range")
        obs_timestamps.append(format_timestamp_us(observed_at_us))

    out_input = args["--out-input"]
    out_manifest = args["--out-manifest"]
    if not out_input or not out_manifest:
        fail("empty output path")
    if os.path.abspath(out_input) == os.path.abspath(out_manifest):
        fail("output paths must be distinct")
    if os.path.exists(out_input) and os.path.exists(out_manifest):
        try:
            if os.path.samefile(out_input, out_manifest):
                fail("output paths must be distinct")
        except OSError:
            fail("cannot inspect output paths")

    input_dir = os.path.dirname(os.path.abspath(out_input))
    manifest_dir = os.path.dirname(os.path.abspath(out_manifest))
    if not os.path.isdir(input_dir) or not os.path.isdir(manifest_dir):
        fail("output directory does not exist")

    seed_str = str(seed)
    base_time_str = format_timestamp_us(base_time_us)
    node_count_str = str(node_count)
    obs_per_node_str = str(obs_per_node)
    interval_us_str = str(interval_us)
    window_us_str = str(window_us)
    window_start_str = format_timestamp_us(window_start_us)
    window_end_str = format_timestamp_us(window_end_us)

    tmp_input_path: str | None = None
    tmp_manifest_path: str | None = None
    try:
        fd_in, tmp_input_path = tempfile.mkstemp(prefix=".np-in-", dir=input_dir)
        input_hasher = hashlib.sha256()
        # Tuple layout kept compact for 100k-record runs.
        logical_rows: list[tuple[str, str, str, str, str, int, int, int, str]] = []
        attempts_parts: list[bytes] = []
        delivery_index = 0

        with os.fdopen(fd_in, "wb") as fin:
            for node_idx in range(1, node_count + 1):
                node_id = f"node-{node_idx:04d}"
                for seq in range(obs_per_node):
                    seq_str = str(seq)
                    obs_ts = obs_timestamps[seq]
                    bytes_delta, packets_sent, packets_lost, latency_us = generate_values(
                        seed_str, node_id, seq_str
                    )
                    lat_str = "null" if latency_us is None else str(latency_us)
                    eid = event_id_hex(dataset_id, node_id, seq_str)
                    phash = payload_hash_hex(
                        dataset_id,
                        node_id,
                        seq_str,
                        eid,
                        obs_ts,
                        interval_us_str,
                        region,
                        network_domain,
                        bytes_delta,
                        packets_sent,
                        packets_lost,
                        lat_str,
                    )
                    line = format_event_line_bytes(
                        dataset_id,
                        node_id,
                        seq_str,
                        eid,
                        obs_ts,
                        interval_us_str,
                        region,
                        network_domain,
                        bytes_delta,
                        packets_sent,
                        packets_lost,
                        lat_str,
                    )
                    raw_line_sha = hashlib.sha256(line).hexdigest()
                    line_nl = line + b"\n"
                    fin.write(line_nl)
                    input_hasher.update(line_nl)
                    logical_rows.append(
                        (eid, phash, node_id, seq_str, obs_ts, bytes_delta, packets_sent, packets_lost, lat_str)
                    )
                    attempts_parts.append(
                        (
                            f'{{"delivery_index":"{delivery_index}",'
                            f'"raw_line_sha256":"{raw_line_sha}",'
                            f'"expected_disposition":"VALID",'
                            f'"expected_reason":null,'
                            f'"event_id":"{eid}"}}'
                        ).encode("ascii")
                    )
                    delivery_index += 1
            fin.flush()

        input_sha256 = input_hasher.hexdigest()
        logical_rows.sort(key=lambda row: row[0])

        fd_mf, tmp_manifest_path = tempfile.mkstemp(prefix=".np-mf-", dir=manifest_dir)
        with os.fdopen(fd_mf, "wb") as fmf:
            header = (
                f'{{"manifest_version":1,"dataset_id":"{dataset_id}",'
                f'"generator_version":"np-gen-v1","seed":"{seed_str}",'
                f'"base_time":"{base_time_str}",'
                f'"generator_config":{{"node_count":"{node_count_str}",'
                f'"observations_per_node":"{obs_per_node_str}",'
                f'"interval_us":"{interval_us_str}","region":"{region}",'
                f'"network_domain":"{network_domain}","mode":"fixed"}},'
                f'"profile":"normal","input_sha256":"{input_sha256}",'
                f'"window_us":"{window_us_str}","window_start":"{window_start_str}",'
                f'"window_end":"{window_end_str}","expected_logical":['
            ).encode("ascii")
            fmf.write(header)
            for idx, row in enumerate(logical_rows):
                eid, phash, node_id, seq_str, obs_ts, bytes_delta, packets_sent, packets_lost, lat_str = row
                if idx > 0:
                    fmf.write(b",")
                bc = format_event_line_bytes(
                    dataset_id,
                    node_id,
                    seq_str,
                    eid,
                    obs_ts,
                    interval_us_str,
                    region,
                    network_domain,
                    bytes_delta,
                    packets_sent,
                    packets_lost,
                    lat_str,
                )
                fmf.write(
                    f'{{"event_id":"{eid}","payload_hash":"{phash}","business_content":'.encode("ascii")
                )
                fmf.write(bc)
                fmf.write(b"}")
            fmf.write(b'],"expected_attempts":[')
            for idx, part in enumerate(attempts_parts):
                if idx > 0:
                    fmf.write(b",")
                fmf.write(part)
            fmf.write(b"]}\n")
            fmf.flush()

        # Reference scope (GA08): caller guarantees fresh output paths; publish via os.replace.
        # Production Go np-gen no-overwrite and publication-cleanup rules are verified at Gate B.
        os.replace(tmp_input_path, out_input)
        tmp_input_path = None
        os.replace(tmp_manifest_path, out_manifest)
        tmp_manifest_path = None
    except OSError:
        safe_unlink(tmp_input_path)
        safe_unlink(tmp_manifest_path)
        fail("failed to write outputs")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
