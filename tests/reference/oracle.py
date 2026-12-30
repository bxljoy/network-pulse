#!/usr/bin/env python3
"""Independent clean-room reference evaluator (np-eval oracle) for NetworkPulse M1.

Implements Spec v0.4 §2–§6, Errata E01–E05, PI-1, and the strict CLI contract
from Brief §7.5. Uses Python standard library only.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from typing import Any, NoReturn

MANIFEST_MAX_BYTES = 134_217_728    # 128 MiB
INPUT_MAX_BYTES = 268_435_456       # 256 MiB
LINE_MAX_BYTES = 65_536             # 64 KiB
MAX_RECORDS = 100_000
MAX_WINDOWS = 100_000
MAX_DEPTH = 32
MAX_INTERVAL_US = 86_400_000_000
I64_MAX = 9_223_372_036_854_775_807

EVENT_TIME_MIN_US = 946684800_000_000       # 2000-01-01T00:00:00.000000Z
EVENT_TIME_MAX_US = 4102444799_999_999      # 2099-12-31T23:59:59.999999Z
ANALYTICAL_MIN_US = 946598400_000_000       # 1999-12-31T00:00:00.000000Z
ANALYTICAL_MAX_US = 4102531200_000_000      # 2100-01-02T00:00:00.000000Z

IDENT_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
UINT_STR_RE = re.compile(r"^(0|[1-9][0-9]*)$")
TS_RE = re.compile(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})\.([0-9]{6})Z$")

_WS_RE = re.compile(rb"[ \t\r\n]*")
_ASCII_STR_RE = re.compile(rb'[\x20-\x21\x23-\x5b\x5d-\x7f]+')
_HEX4_RE = re.compile(rb"[0-9A-Fa-f]{4}")
_JSON_NUM_RE = re.compile(rb"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?")
_DIGITS_RE = re.compile(rb"[0-9]")

_DAYS_IN_MONTH = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)

_SIMPLE_ESCAPES = {
    0x22: '"',
    0x5C: "\\",
    0x2F: "/",
    0x62: "\b",
    0x66: "\f",
    0x6E: "\n",
    0x72: "\r",
    0x74: "\t",
}

MANIFEST_TOP_KEYS = frozenset({
    "manifest_version",
    "dataset_id",
    "generator_version",
    "seed",
    "base_time",
    "generator_config",
    "profile",
    "input_sha256",
    "window_us",
    "window_start",
    "window_end",
    "expected_logical",
    "expected_attempts",
})
GEN_CONFIG_KEYS = frozenset({
    "node_count",
    "observations_per_node",
    "interval_us",
    "region",
    "network_domain",
    "mode",
})
LOGICAL_ITEM_KEYS = frozenset({"event_id", "payload_hash", "business_content"})
ATTEMPT_ITEM_KEYS = frozenset({
    "delivery_index",
    "raw_line_sha256",
    "expected_disposition",
    "expected_reason",
    "event_id",
})
BUSINESS_KEYS = frozenset({
    "schema_version",
    "dataset_id",
    "node_id",
    "stream_id",
    "source_seq",
    "event_id",
    "observed_at",
    "interval_us",
    "region",
    "network_domain",
    "bytes_delta",
    "packets_sent",
    "packets_lost",
    "latency_us",
})
ROW_ALLOWED_KEYS = BUSINESS_KEYS | {"ingested_at"}
ROW_REASONS = frozenset({
    "LINE_TOO_LARGE",
    "INVALID_JSON",
    "DUPLICATE_KEY",
    "SCHEMA_VERSION",
    "FIELD_SHAPE",
    "DOMAIN_RANGE",
    "IDENTITY_MISMATCH",
    "DATASET_MISMATCH",
})
DISPOSITIONS = frozenset({"VALID", "DUPLICATE", "CONFLICT", "INVALID"})


class _RawNum:
    """Wrapper preserving the exact raw JSON numeric token string (never float-coerced)."""

    __slots__ = ("token",)

    def __init__(self, token: str) -> None:
        self.token = token


class _RawObj:
    """Ordered pair list preserving duplicate decoded keys until Phase 2."""

    __slots__ = ("items",)

    def __init__(self, items: list[tuple[str, Any]]) -> None:
        self.items = items


class _ScanFault(Exception):
    def __init__(self, kind: str) -> None:
        super().__init__(kind)
        self.kind = kind  # "SYNTAX" or "DEPTH"


class _ManifestError(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class _RunError(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def _fail_usage(msg: str) -> NoReturn:
    try:
        sys.stderr.buffer.write(f"error: {msg}\n".encode("ascii"))
        sys.stderr.buffer.flush()
    except OSError:
        pass
    os._exit(4)


def _emit_stdout_and_exit(chunks_iter: Any, exit_code: int) -> NoReturn:
    """Write result JSON bytes cleanly; exit 4 with sanitized stderr on pipe/write failure."""
    out = sys.stdout.buffer
    try:
        for chunk in chunks_iter:
            out.write(chunk)
        out.write(b"\n")
        out.flush()
    except OSError:
        try:
            sys.stderr.buffer.write(b"error: output write failed\n")
            sys.stderr.buffer.flush()
        except OSError:
            pass
        os._exit(4)
    os._exit(exit_code)


def _emit_run_error(
    reason: str,
    manifest_sha: str | None,
    input_sha: str | None,
    dataset_id: str | None,
) -> NoReturn:
    obj = {
        "result_version": 1,
        "dataset_id": dataset_id,
        "status": "run_error",
        "certified": False,
        "snapshot": {"manifest_sha256": manifest_sha, "input_sha256": input_sha},
        "run_error_reason": reason,
        "reconciliation": None,
        "aggregates": None,
    }
    raw = json.dumps(obj, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    _emit_stdout_and_exit((raw,), 4)


def _parse_args(argv: list[str]) -> tuple[str, str]:
    parsed: dict[str, str] = {}
    i = 0
    n = len(argv)
    allowed = ("--manifest", "--input")
    while i < n:
        tok = argv[i]
        if tok not in allowed:
            _fail_usage("unknown or invalid argument")
        if tok in parsed:
            _fail_usage("duplicate argument")
        if i + 1 >= n:
            _fail_usage("missing argument value")
        parsed[tok] = argv[i + 1]
        i += 2
    if len(parsed) != 2:
        _fail_usage("missing required argument")
    return parsed["--manifest"], parsed["--input"]


# --- Timestamp math ---

def _is_leap(year: int) -> bool:
    return (year % 4 == 0 and year % 100 != 0) or (year % 400 == 0)


def _days_from_civil(y: int, m: int, d: int) -> int:
    y -= 1 if m <= 2 else 0
    era = y // 400
    yoe = y - era * 400
    doy = (153 * (m + (-3 if m > 2 else 9)) + 2) // 5 + d - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - 719468


def _civil_from_days(z: int) -> tuple[int, int, int]:
    z += 719468
    era = z // 146097
    doe = z - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    y = yoe + era * 400
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    d = doy - (153 * mp + 2) // 5 + 1
    m = mp + (3 if mp < 10 else -9)
    return (y + (1 if m <= 2 else 0), m, d)


def _parse_ts_us(s: Any) -> int | None:
    if not isinstance(s, str):
        return None
    m = TS_RE.fullmatch(s)
    if m is None:
        return None
    year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
    hour, minute, second, usec = int(m.group(4)), int(m.group(5)), int(m.group(6)), int(m.group(7))
    if month < 1 or month > 12:
        return None
    dim = _DAYS_IN_MONTH[month - 1]
    if month == 2 and _is_leap(year):
        dim = 29
    if day < 1 or day > dim or hour > 23 or minute > 59 or second > 59:
        return None
    return ((_days_from_civil(year, month, day) * 86_400) + hour * 3600 + minute * 60 + second) * 1_000_000 + usec


def _format_ts_us(epoch_us: int) -> str:
    total_sec, usec = divmod(epoch_us, 1_000_000)
    days, rem_sec = divmod(total_sec, 86_400)
    hour, rem_sec = divmod(rem_sec, 3600)
    minute, second = divmod(rem_sec, 60)
    year, month, day = _civil_from_days(days)
    return f"{year:04d}-{month:02d}-{day:02d}T{hour:02d}:{minute:02d}:{second:02d}.{usec:06d}Z"


# --- Strict RFC 8259 byte-order JSON scanner (E01 step 2) ---

class _ByteOrderJsonScanner:
    """Scans bytes inline validating UTF-8, escapes, surrogates, syntax, and depth.

    Does NOT check duplicate keys during the scan so that a depth-33 fault
    encountered after an earlier duplicate key still wins per E01 step 2.
    """

    def __init__(self, data: bytes) -> None:
        self.data = data
        self.n = len(data)
        self.pos = 0

    def _skip_ws(self) -> None:
        m = _WS_RE.match(self.data, self.pos)
        if m is not None:
            self.pos = m.end()

    def _decode_utf8_char(self) -> str:
        data = self.data
        pos = self.pos
        n = self.n
        b0 = data[pos]
        if b0 < 0x80:
            if b0 < 0x20:
                raise _ScanFault("SYNTAX")
            self.pos = pos + 1
            return chr(b0)
        if 0xC2 <= b0 <= 0xDF:
            if pos + 2 > n or (data[pos + 1] & 0xC0) != 0x80:
                raise _ScanFault("SYNTAX")
            self.pos = pos + 2
            return data[pos : pos + 2].decode("utf-8", "strict")
        if 0xE0 <= b0 <= 0xEF:
            if pos + 3 > n:
                raise _ScanFault("SYNTAX")
            b1, b2 = data[pos + 1], data[pos + 2]
            if (b1 & 0xC0) != 0x80 or (b2 & 0xC0) != 0x80:
                raise _ScanFault("SYNTAX")
            if (b0 == 0xE0 and b1 < 0xA0) or (b0 == 0xED and b1 >= 0xA0):
                raise _ScanFault("SYNTAX")
            self.pos = pos + 3
            return data[pos : pos + 3].decode("utf-8", "strict")
        if 0xF0 <= b0 <= 0xF4:
            if pos + 4 > n:
                raise _ScanFault("SYNTAX")
            b1, b2, b3 = data[pos + 1], data[pos + 2], data[pos + 3]
            if (b1 & 0xC0) != 0x80 or (b2 & 0xC0) != 0x80 or (b3 & 0xC0) != 0x80:
                raise _ScanFault("SYNTAX")
            if (b0 == 0xF0 and b1 < 0x90) or (b0 == 0xF4 and b1 > 0x8F):
                raise _ScanFault("SYNTAX")
            self.pos = pos + 4
            return data[pos : pos + 4].decode("utf-8", "strict")
        raise _ScanFault("SYNTAX")

    def _hex4(self) -> int:
        if self.pos + 4 > self.n:
            raise _ScanFault("SYNTAX")
        chunk = self.data[self.pos : self.pos + 4]
        if _HEX4_RE.fullmatch(chunk) is None:
            raise _ScanFault("SYNTAX")
        self.pos += 4
        return int(chunk, 16)

    def _parse_string(self) -> str:
        if self.pos >= self.n or self.data[self.pos] != 0x22:
            raise _ScanFault("SYNTAX")
        self.pos += 1
        data = self.data
        n = self.n
        parts: list[str] = []
        while self.pos < n:
            m = _ASCII_STR_RE.match(data, self.pos)
            if m is not None:
                parts.append(m.group(0).decode("ascii"))
                self.pos = m.end()
                if self.pos >= n:
                    break
            b = data[self.pos]
            if b == 0x22:
                self.pos += 1
                return "".join(parts)
            if b == 0x5C:
                self.pos += 1
                if self.pos >= n:
                    raise _ScanFault("SYNTAX")
                esc = data[self.pos]
                self.pos += 1
                s = _SIMPLE_ESCAPES.get(esc)
                if s is not None:
                    parts.append(s)
                elif esc == 0x75:
                    code = self._hex4()
                    if 0xD800 <= code <= 0xDBFF:
                        if self.pos + 2 > n or data[self.pos] != 0x5C or data[self.pos + 1] != 0x75:
                            raise _ScanFault("SYNTAX")
                        self.pos += 2
                        low = self._hex4()
                        if not (0xDC00 <= low <= 0xDFFF):
                            raise _ScanFault("SYNTAX")
                        cp = 0x10000 + ((code - 0xD800) << 10) + (low - 0xDC00)
                        parts.append(chr(cp))
                    elif 0xDC00 <= code <= 0xDFFF:
                        raise _ScanFault("SYNTAX")
                    else:
                        parts.append(chr(code))
                else:
                    raise _ScanFault("SYNTAX")
            else:
                parts.append(self._decode_utf8_char())
        raise _ScanFault("SYNTAX")

    def _parse_number(self) -> _RawNum:
        m = _JSON_NUM_RE.match(self.data, self.pos)
        if m is None:
            raise _ScanFault("SYNTAX")
        end = m.end()
        # Catch leading zero such as 01 or 0.x bad follow-up digit.
        if end < self.n and _DIGITS_RE.match(self.data, end) is not None:
            raise _ScanFault("SYNTAX")
        tok = m.group(0).decode("ascii")
        self.pos = end
        return _RawNum(tok)

    def _parse_value(self, depth: int) -> Any:
        if self.pos >= self.n:
            raise _ScanFault("SYNTAX")
        b = self.data[self.pos]
        if b == 0x7B:
            return self._parse_object(depth + 1)
        if b == 0x5B:
            return self._parse_array(depth + 1)
        if b == 0x22:
            return self._parse_string()
        if b == 0x74:
            if self.data[self.pos : self.pos + 4] == b"true":
                self.pos += 4
                return True
            raise _ScanFault("SYNTAX")
        if b == 0x66:
            if self.data[self.pos : self.pos + 5] == b"false":
                self.pos += 5
                return False
            raise _ScanFault("SYNTAX")
        if b == 0x6E:
            if self.data[self.pos : self.pos + 4] == b"null":
                self.pos += 4
                return None
            raise _ScanFault("SYNTAX")
        if b == 0x2D or (0x30 <= b <= 0x39):
            return self._parse_number()
        raise _ScanFault("SYNTAX")

    def _parse_object(self, depth: int) -> _RawObj:
        if depth > MAX_DEPTH:
            raise _ScanFault("DEPTH")
        self.pos += 1
        self._skip_ws()
        items: list[tuple[str, Any]] = []
        if self.pos < self.n and self.data[self.pos] == 0x7D:
            self.pos += 1
            return _RawObj(items)
        while True:
            self._skip_ws()
            key = self._parse_string()
            self._skip_ws()
            if self.pos >= self.n or self.data[self.pos] != 0x3A:
                raise _ScanFault("SYNTAX")
            self.pos += 1
            self._skip_ws()
            val = self._parse_value(depth)
            items.append((key, val))
            self._skip_ws()
            if self.pos >= self.n:
                raise _ScanFault("SYNTAX")
            sep = self.data[self.pos]
            if sep == 0x7D:
                self.pos += 1
                return _RawObj(items)
            if sep == 0x2C:
                self.pos += 1
                continue
            raise _ScanFault("SYNTAX")

    def _parse_array(self, depth: int) -> list[Any]:
        if depth > MAX_DEPTH:
            raise _ScanFault("DEPTH")
        self.pos += 1
        self._skip_ws()
        arr: list[Any] = []
        if self.pos < self.n and self.data[self.pos] == 0x5D:
            self.pos += 1
            return arr
        while True:
            self._skip_ws()
            arr.append(self._parse_value(depth))
            self._skip_ws()
            if self.pos >= self.n:
                raise _ScanFault("SYNTAX")
            sep = self.data[self.pos]
            if sep == 0x5D:
                self.pos += 1
                return arr
            if sep == 0x2C:
                self.pos += 1
                continue
            raise _ScanFault("SYNTAX")

    def scan(self) -> Any:
        if self.data[:3] == b"\xef\xbb\xbf":
            raise _ScanFault("SYNTAX")
        self._skip_ws()
        if self.pos >= self.n:
            raise _ScanFault("SYNTAX")
        val = self._parse_value(0)
        self._skip_ws()
        if self.pos != self.n:
            raise _ScanFault("SYNTAX")
        return val


def _check_and_convert_duplicates(node: Any) -> Any:
    """Phase 2 duplicate-key check across all objects; raises ValueError on duplicate."""
    if isinstance(node, _RawObj):
        out: dict[str, Any] = {}
        for k, v in node.items:
            if k in out:
                raise ValueError("duplicate key")
            out[k] = _check_and_convert_duplicates(v)
        return out
    if isinstance(node, list):
        return [_check_and_convert_duplicates(x) for x in node]
    return node


def _is_ident(val: Any) -> bool:
    return isinstance(val, str) and IDENT_RE.fullmatch(val) is not None


def _is_hex64(val: Any) -> bool:
    return isinstance(val, str) and HEX64_RE.fullmatch(val) is not None


def _parse_uint_str(val: Any, low: int, high: int) -> int | None:
    if not isinstance(val, str) or UINT_STR_RE.fullmatch(val) is None:
        return None
    if len(val) > len(str(high)):
        return None
    n = int(val)
    if n < low or n > high:
        return None
    return n


def _is_canonical_uint_num(val: Any) -> bool:
    return isinstance(val, _RawNum) and UINT_STR_RE.fullmatch(val.token) is not None


def _parse_uint_num_range(tok: str, low: int, high: int) -> int | None:
    if len(tok) > len(str(high)):
        return None
    n = int(tok)
    if n < low or n > high:
        return None
    return n


def _compute_event_id(dataset_id: str, node_id: str, stream_id: str, source_seq: int) -> str:
    return hashlib.sha256(
        f"np-id-v1|{dataset_id}|{node_id}|{stream_id}|{source_seq}".encode("ascii")
    ).hexdigest()


def _compute_payload_hash(bc: tuple[Any, ...]) -> str:
    (
        dataset_id, node_id, stream_id, source_seq, eid, obs,
        interval_us, region, domain, bdelta, psent, plost, lat,
    ) = bc
    lat_s = "null" if lat is None else str(lat)
    pre = (
        f"np-payload-v1|1|{dataset_id}|{node_id}|{stream_id}|{source_seq}|{eid}|"
        f"{obs}|{interval_us}|{region}|{domain}|{bdelta}|{psent}|{plost}|{lat_s}"
    )
    return hashlib.sha256(pre.encode("ascii")).hexdigest()


# --- Manifest loading & E01 validation ---

def _read_bounded_manifest(path: str, max_bytes: int = MANIFEST_MAX_BYTES) -> tuple[bytes, str]:
    """E01 step 1: read unbuffered <= max_bytes; constrain each read to remaining+1."""
    buf = bytearray()
    h = hashlib.sha256()
    total = 0
    try:
        # buffering=0 (io.FileIO) returns available bytes immediately without waiting for EOF/full buffer.
        with open(path, "rb", buffering=0) as f:
            while True:
                want = min(65_536, (max_bytes - total) + 1)
                chunk = f.read(want)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_bytes:
                    raise _RunError("RESOURCE_LIMIT")
                h.update(chunk)
                buf.extend(chunk)
    except OSError as exc:
        raise _RunError("MANIFEST_IO") from exc
    return bytes(buf), h.hexdigest()


def _validate_business_shape_4a(bc: Any) -> tuple[Any, ...] | None:
    """Validate single-field shape/bounds of a manifest business_content object (no cross-field!)."""
    if not isinstance(bc, dict) or set(bc.keys()) != BUSINESS_KEYS:
        return None
    sv = bc["schema_version"]
    if not isinstance(sv, _RawNum) or sv.token != "1":
        return None
    ds = bc["dataset_id"]
    node = bc["node_id"]
    region = bc["region"]
    domain = bc["network_domain"]
    stream = bc["stream_id"]
    if not (_is_ident(ds) and _is_ident(node) and _is_ident(region) and _is_ident(domain)):
        return None
    if stream != "interval-v1":
        return None
    eid = bc["event_id"]
    if not _is_hex64(eid):
        return None
    obs = bc["observed_at"]
    obs_us = _parse_ts_us(obs)
    if obs_us is None or obs_us < EVENT_TIME_MIN_US or obs_us > EVENT_TIME_MAX_US:
        return None
    if not _is_canonical_uint_num(bc["source_seq"]):
        return None
    seq = _parse_uint_num_range(bc["source_seq"].token, 0, I64_MAX)
    if seq is None:
        return None
    if not _is_canonical_uint_num(bc["interval_us"]):
        return None
    ius = _parse_uint_num_range(bc["interval_us"].token, 1, MAX_INTERVAL_US)
    if ius is None:
        return None
    for fld in ("bytes_delta", "packets_sent", "packets_lost"):
        if not _is_canonical_uint_num(bc[fld]):
            return None
    bdelta = _parse_uint_num_range(bc["bytes_delta"].token, 0, I64_MAX)
    psent = _parse_uint_num_range(bc["packets_sent"].token, 0, I64_MAX)
    plost = _parse_uint_num_range(bc["packets_lost"].token, 0, I64_MAX)
    if bdelta is None or psent is None or plost is None:
        return None
    lat_raw = bc["latency_us"]
    if lat_raw is None:
        lat: int | None = None
    elif _is_canonical_uint_num(lat_raw):
        lat = _parse_uint_num_range(lat_raw.token, 0, I64_MAX)
        if lat is None:
            return None
    else:
        return None
    return (
        ds, node, stream, seq, eid, obs,
        ius, region, domain, bdelta, psent, plost, lat, obs_us,
    )


def _validate_manifest(raw: bytes) -> dict[str, Any]:
    # Phase 2a: byte-order syntax, UTF-8, escapes, surrogates, depth <= 32
    try:
        raw_root = _ByteOrderJsonScanner(raw).scan()
    except _ScanFault as exc:
        if exc.kind == "DEPTH":
            raise _ManifestError("RESOURCE_LIMIT") from exc
        raise _ManifestError("MANIFEST_INVALID") from exc

    # Phase 2b: duplicate decoded keys
    try:
        root = _check_and_convert_duplicates(raw_root)
    except ValueError as exc:
        raise _ManifestError("MANIFEST_INVALID") from exc

    # Phase 3: object root and lengths of recognized expected_* arrays
    if not isinstance(root, dict):
        raise _ManifestError("MANIFEST_INVALID")
    exp_log_raw = root.get("expected_logical")
    if isinstance(exp_log_raw, list) and len(exp_log_raw) > MAX_RECORDS:
        raise _ManifestError("RESOURCE_LIMIT")
    exp_att_raw = root.get("expected_attempts")
    if isinstance(exp_att_raw, list) and len(exp_att_raw) > MAX_RECORDS:
        raise _ManifestError("RESOURCE_LIMIT")

    # Phase 4a: shape and single values (PI-1)
    if set(root.keys()) != MANIFEST_TOP_KEYS:
        raise _ManifestError("MANIFEST_INVALID")
    mv = root["manifest_version"]
    if not isinstance(mv, _RawNum) or mv.token != "1":
        raise _ManifestError("MANIFEST_INVALID")
    dataset_id = root["dataset_id"]
    if not _is_ident(dataset_id):
        raise _ManifestError("MANIFEST_INVALID")
    profile = root["profile"]
    if not isinstance(profile, str) or profile not in ("normal", "curated"):
        raise _ManifestError("MANIFEST_INVALID")

    gen_ver = root["generator_version"]
    seed_raw = root["seed"]
    base_time_raw = root["base_time"]
    gen_cfg = root["generator_config"]
    seed_val: int | None = None
    base_time_us: int | None = None
    cfg_parsed: dict[str, Any] | None = None

    if profile == "normal":
        if gen_ver != "np-gen-v1":
            raise _ManifestError("MANIFEST_INVALID")
        seed_val = _parse_uint_str(seed_raw, 0, I64_MAX)
        if seed_val is None:
            raise _ManifestError("MANIFEST_INVALID")
        base_time_us = _parse_ts_us(base_time_raw)
        if base_time_us is None or base_time_us < EVENT_TIME_MIN_US or base_time_us > EVENT_TIME_MAX_US:
            raise _ManifestError("MANIFEST_INVALID")
        if not isinstance(gen_cfg, dict) or set(gen_cfg.keys()) != GEN_CONFIG_KEYS:
            raise _ManifestError("MANIFEST_INVALID")
        nc = _parse_uint_str(gen_cfg["node_count"], 1, MAX_RECORDS)
        opn = _parse_uint_str(gen_cfg["observations_per_node"], 1, MAX_RECORDS)
        ius = _parse_uint_str(gen_cfg["interval_us"], 1, MAX_INTERVAL_US)
        if nc is None or opn is None or ius is None:
            raise _ManifestError("MANIFEST_INVALID")
        if not (_is_ident(gen_cfg["region"]) and _is_ident(gen_cfg["network_domain"])):
            raise _ManifestError("MANIFEST_INVALID")
        if gen_cfg["mode"] != "fixed":
            raise _ManifestError("MANIFEST_INVALID")
        cfg_parsed = {
            "node_count": nc,
            "observations_per_node": opn,
            "interval_us": ius,
            "region": gen_cfg["region"],
            "network_domain": gen_cfg["network_domain"],
        }
    else:
        if gen_ver is not None or seed_raw is not None or base_time_raw is not None or gen_cfg is not None:
            raise _ManifestError("MANIFEST_INVALID")

    input_sha256 = root["input_sha256"]
    if not _is_hex64(input_sha256):
        raise _ManifestError("MANIFEST_INVALID")
    window_us = _parse_uint_str(root["window_us"], 1, MAX_INTERVAL_US)
    if window_us is None:
        raise _ManifestError("MANIFEST_INVALID")
    ws_us = _parse_ts_us(root["window_start"])
    we_us = _parse_ts_us(root["window_end"])
    if (
        ws_us is None or we_us is None
        or ws_us < ANALYTICAL_MIN_US or ws_us > ANALYTICAL_MAX_US
        or we_us < ANALYTICAL_MIN_US or we_us > ANALYTICAL_MAX_US
    ):
        raise _ManifestError("MANIFEST_INVALID")

    if not isinstance(exp_log_raw, list) or not isinstance(exp_att_raw, list):
        raise _ManifestError("MANIFEST_INVALID")

    parsed_logical_4a: list[tuple[str, str, tuple[Any, ...]]] = []
    for item in exp_log_raw:
        if not isinstance(item, dict) or set(item.keys()) != LOGICAL_ITEM_KEYS:
            raise _ManifestError("MANIFEST_INVALID")
        item_eid = item["event_id"]
        item_ph = item["payload_hash"]
        if not (_is_hex64(item_eid) and _is_hex64(item_ph)):
            raise _ManifestError("MANIFEST_INVALID")
        bc_tuple = _validate_business_shape_4a(item["business_content"])
        if bc_tuple is None:
            raise _ManifestError("MANIFEST_INVALID")
        parsed_logical_4a.append((item_eid, item_ph, bc_tuple))

    parsed_attempts_4a: list[tuple[int, str, str, str | None, str | None]] = []
    for item in exp_att_raw:
        if not isinstance(item, dict) or set(item.keys()) != ATTEMPT_ITEM_KEYS:
            raise _ManifestError("MANIFEST_INVALID")
        di = _parse_uint_str(item["delivery_index"], 0, MAX_RECORDS - 1)
        if di is None:
            raise _ManifestError("MANIFEST_INVALID")
        rsha = item["raw_line_sha256"]
        if not _is_hex64(rsha):
            raise _ManifestError("MANIFEST_INVALID")
        disp = item["expected_disposition"]
        if not isinstance(disp, str) or disp not in DISPOSITIONS:
            raise _ManifestError("MANIFEST_INVALID")
        reason = item["expected_reason"]
        if reason is not None and (not isinstance(reason, str) or reason not in ROW_REASONS):
            raise _ManifestError("MANIFEST_INVALID")
        aeid = item["event_id"]
        if aeid is not None and not _is_hex64(aeid):
            raise _ManifestError("MANIFEST_INVALID")
        parsed_attempts_4a.append((di, rsha, disp, reason, aeid))

    # Phase 4b: window range (positive ordered & aligned)
    if ws_us >= we_us or (ws_us % window_us) != 0 or (we_us % window_us) != 0:
        raise _ManifestError("MANIFEST_INVALID")

    # Phase 4c: window count
    window_count = (we_us - ws_us) // window_us
    if window_count < 1 or window_count > MAX_WINDOWS:
        raise _ManifestError("RESOURCE_LIMIT")

    # Phase 4d: cross-field invariants (PI-1)
    if profile == "normal":
        assert cfg_parsed is not None and base_time_us is not None
        if cfg_parsed["node_count"] * cfg_parsed["observations_per_node"] > MAX_RECORDS:
            raise _ManifestError("MANIFEST_INVALID")

    expected_logical_map: dict[str, tuple[tuple[Any, ...], str]] = {}
    for item_eid, item_ph, bc_ext in parsed_logical_4a:
        bc = bc_ext[:13]
        obs_us = bc_ext[13]
        (ds, node, stream, seq, bc_eid, obs, ius, region, domain, bdelta, psent, plost, lat) = bc
        if plost > psent:
            raise _ManifestError("MANIFEST_INVALID")
        interval_start_us = obs_us - ius
        if interval_start_us < EVENT_TIME_MIN_US or interval_start_us > EVENT_TIME_MAX_US:
            raise _ManifestError("MANIFEST_INVALID")
        if interval_start_us < ws_us or interval_start_us >= we_us:
            raise _ManifestError("MANIFEST_INVALID")
        if ds != dataset_id:
            raise _ManifestError("MANIFEST_INVALID")
        if _compute_event_id(ds, node, stream, seq) != bc_eid or item_eid != bc_eid:
            raise _ManifestError("MANIFEST_INVALID")
        if _compute_payload_hash(bc) != item_ph:
            raise _ManifestError("MANIFEST_INVALID")
        if item_eid in expected_logical_map:
            raise _ManifestError("MANIFEST_INVALID")
        expected_logical_map[item_eid] = (bc, item_ph)

    expected_attempts_map: dict[int, dict[str, Any]] = {}
    valid_by_id: dict[str, list[int]] = {}
    dup_by_id: dict[str, list[int]] = {}
    conflict_by_id: dict[str, list[int]] = {}

    for di, rsha, disp, reason, aeid in parsed_attempts_4a:
        if di in expected_attempts_map:
            raise _ManifestError("MANIFEST_INVALID")
        if disp == "INVALID":
            if reason is None or aeid is not None:
                raise _ManifestError("MANIFEST_INVALID")
        else:
            if reason is not None or aeid is None:
                raise _ManifestError("MANIFEST_INVALID")
            if disp == "VALID":
                valid_by_id.setdefault(aeid, []).append(di)
            elif disp == "DUPLICATE":
                dup_by_id.setdefault(aeid, []).append(di)
            elif disp == "CONFLICT":
                conflict_by_id.setdefault(aeid, []).append(di)
        expected_attempts_map[di] = {
            "raw_line_sha256": rsha,
            "disposition": disp,
            "reason": reason,
            "event_id": aeid,
        }

    # Indexes must cover exactly 0..len-1
    if len(expected_attempts_map) > 0:
        if set(expected_attempts_map.keys()) != set(range(len(expected_attempts_map))):
            raise _ManifestError("MANIFEST_INVALID")

    # Logical / VALID / DUPLICATE / CONFLICT consistency rules
    for lid in expected_logical_map:
        v_list = valid_by_id.get(lid, [])
        if len(v_list) != 1:
            raise _ManifestError("MANIFEST_INVALID")
        if lid in conflict_by_id:
            raise _ManifestError("MANIFEST_INVALID")
        v_idx = v_list[0]
        for d_idx in dup_by_id.get(lid, []):
            if d_idx <= v_idx:
                raise _ManifestError("MANIFEST_INVALID")
    for vid in valid_by_id:
        if vid not in expected_logical_map:
            raise _ManifestError("MANIFEST_INVALID")
    for did in dup_by_id:
        if did not in expected_logical_map:
            raise _ManifestError("MANIFEST_INVALID")
    for cid, c_list in conflict_by_id.items():
        if len(c_list) < 2:
            raise _ManifestError("MANIFEST_INVALID")
        if cid in expected_logical_map or cid in valid_by_id or cid in dup_by_id:
            raise _ManifestError("MANIFEST_INVALID")

    # Normal profile complete unique grid check
    if profile == "normal":
        assert cfg_parsed is not None and base_time_us is not None
        nc = cfg_parsed["node_count"]
        opn = cfg_parsed["observations_per_node"]
        ius = cfg_parsed["interval_us"]
        reg = cfg_parsed["region"]
        dom = cfg_parsed["network_domain"]
        expected_total = nc * opn
        if len(expected_logical_map) != expected_total or len(expected_attempts_map) != expected_total:
            raise _ManifestError("MANIFEST_INVALID")
        if dup_by_id or conflict_by_id:
            raise _ManifestError("MANIFEST_INVALID")
        # Check every attempt is VALID
        for att in expected_attempts_map.values():
            if att["disposition"] != "VALID":
                raise _ManifestError("MANIFEST_INVALID")
        seen_grid: set[tuple[str, int]] = set()
        for seq in range(opn):
            i_start = base_time_us + seq * ius
            obs_t = base_time_us + (seq + 1) * ius
            if obs_t > I64_MAX or i_start < EVENT_TIME_MIN_US or obs_t > EVENT_TIME_MAX_US:
                raise _ManifestError("MANIFEST_INVALID")
            if i_start < ws_us or i_start >= we_us:
                raise _ManifestError("MANIFEST_INVALID")
        for bc, _ph in expected_logical_map.values():
            ds, node, stream, seq, _eid, obs, b_ius, b_reg, b_dom, *_ = bc
            if b_reg != reg or b_dom != dom or b_ius != ius or stream != "interval-v1":
                raise _ManifestError("MANIFEST_INVALID")
            if not node.startswith("node-"):
                raise _ManifestError("MANIFEST_INVALID")
            idx_str = node[5:]
            if not idx_str or not idx_str.isascii() or not idx_str.isdigit() or len(idx_str) > 6:
                raise _ManifestError("MANIFEST_INVALID")
            node_idx = int(idx_str)
            if node_idx < 1 or node_idx > nc or node != f"node-{node_idx:04d}":
                raise _ManifestError("MANIFEST_INVALID")
            if seq < 0 or seq >= opn:
                raise _ManifestError("MANIFEST_INVALID")
            expected_obs = _format_ts_us(base_time_us + (seq + 1) * ius)
            if obs != expected_obs:
                raise _ManifestError("MANIFEST_INVALID")
            key = (node, seq)
            if key in seen_grid:
                raise _ManifestError("MANIFEST_INVALID")
            seen_grid.add(key)
        if len(seen_grid) != expected_total:
            raise _ManifestError("MANIFEST_INVALID")

    return {
        "dataset_id": dataset_id,
        "input_sha256": input_sha256,
        "window_us": window_us,
        "window_start_us": ws_us,
        "window_end_us": we_us,
        "window_count": window_count,
        "expected_logical": expected_logical_map,
        "expected_attempts": expected_attempts_map,
    }


# --- Row validation (Spec §2 precedence 1..8) ---

def _validate_row(content: bytes, manifest_dataset_id: str) -> tuple[str | None, tuple[Any, ...] | None, str | None, int]:
    """Return (reason, business_tuple_13, payload_hash, interval_start_us).

    For valid row: reason=None. For invalid row: tuple/hash/interval_start unused.
    """
    # Step 2: INVALID_JSON (depth > 32, UTF-8, BOM, syntax, blank, trailing, non-object root)
    try:
        raw_root = _ByteOrderJsonScanner(content).scan()
    except _ScanFault:
        return "INVALID_JSON", None, None, 0
    if not isinstance(raw_root, _RawObj):
        return "INVALID_JSON", None, None, 0

    # Step 3: DUPLICATE_KEY
    try:
        obj = _check_and_convert_duplicates(raw_root)
    except ValueError:
        return "DUPLICATE_KEY", None, None, 0

    # Step 4: SCHEMA_VERSION
    if "schema_version" not in obj:
        return "SCHEMA_VERSION", None, None, 0
    sv = obj["schema_version"]
    if not isinstance(sv, _RawNum) or sv.token != "1":
        return "SCHEMA_VERSION", None, None, 0

    # Step 5: FIELD_SHAPE
    keys = set(obj.keys())
    if not BUSINESS_KEYS.issubset(keys) or not keys.issubset(ROW_ALLOWED_KEYS):
        return "FIELD_SHAPE", None, None, 0
    for str_field in ("dataset_id", "node_id", "stream_id", "event_id", "observed_at", "region", "network_domain"):
        if not isinstance(obj[str_field], str):
            return "FIELD_SHAPE", None, None, 0
    if "ingested_at" in obj and not isinstance(obj["ingested_at"], str):
        return "FIELD_SHAPE", None, None, 0
    for num_field in ("source_seq", "interval_us", "bytes_delta", "packets_sent", "packets_lost"):
        if not _is_canonical_uint_num(obj[num_field]):
            return "FIELD_SHAPE", None, None, 0
    lat_raw = obj["latency_us"]
    if lat_raw is not None and not _is_canonical_uint_num(lat_raw):
        return "FIELD_SHAPE", None, None, 0

    # Step 6: DOMAIN_RANGE
    ds = obj["dataset_id"]
    node = obj["node_id"]
    region = obj["region"]
    domain = obj["network_domain"]
    stream = obj["stream_id"]
    if not (_is_ident(ds) and _is_ident(node) and _is_ident(region) and _is_ident(domain)):
        return "DOMAIN_RANGE", None, None, 0
    if stream != "interval-v1":
        return "DOMAIN_RANGE", None, None, 0
    seq = _parse_uint_num_range(obj["source_seq"].token, 0, I64_MAX)
    ius = _parse_uint_num_range(obj["interval_us"].token, 1, MAX_INTERVAL_US)
    bdelta = _parse_uint_num_range(obj["bytes_delta"].token, 0, I64_MAX)
    psent = _parse_uint_num_range(obj["packets_sent"].token, 0, I64_MAX)
    plost = _parse_uint_num_range(obj["packets_lost"].token, 0, I64_MAX)
    if seq is None or ius is None or bdelta is None or psent is None or plost is None:
        return "DOMAIN_RANGE", None, None, 0
    if plost > psent:
        return "DOMAIN_RANGE", None, None, 0
    if lat_raw is None:
        lat: int | None = None
    else:
        lat = _parse_uint_num_range(lat_raw.token, 0, I64_MAX)
        if lat is None:
            return "DOMAIN_RANGE", None, None, 0
    obs = obj["observed_at"]
    obs_us = _parse_ts_us(obs)
    if obs_us is None or obs_us < EVENT_TIME_MIN_US or obs_us > EVENT_TIME_MAX_US:
        return "DOMAIN_RANGE", None, None, 0
    interval_start_us = obs_us - ius
    if interval_start_us < EVENT_TIME_MIN_US or interval_start_us > EVENT_TIME_MAX_US:
        return "DOMAIN_RANGE", None, None, 0
    if "ingested_at" in obj:
        ia_us = _parse_ts_us(obj["ingested_at"])
        if ia_us is None or ia_us < EVENT_TIME_MIN_US or ia_us > EVENT_TIME_MAX_US:
            return "DOMAIN_RANGE", None, None, 0

    # Step 7: IDENTITY_MISMATCH
    eid = obj["event_id"]
    expected_eid = _compute_event_id(ds, node, stream, seq)
    if eid != expected_eid:
        return "IDENTITY_MISMATCH", None, None, 0

    # Step 8: DATASET_MISMATCH
    if ds != manifest_dataset_id:
        return "DATASET_MISMATCH", None, None, 0

    bc = (ds, node, stream, seq, eid, obs, ius, region, domain, bdelta, psent, plost, lat)
    ph = _compute_payload_hash(bc)
    return None, bc, ph, interval_start_us


# --- Streaming binary input reader & framing (Spec §2, E01 step 5) ---

def _process_input(
    input_path: str,
    manifest: dict[str, Any],
    max_bytes: int = INPUT_MAX_BYTES,
    max_records: int = MAX_RECORDS,
) -> tuple[str, list[dict[str, Any]], dict[str, list[tuple[int, tuple[Any, ...], str, int]]]]:
    """Stream input unbuffered with binary CR hold-back framing, raw cap, and attempt cap.

    Constrains every raw read to min(65536, remaining_quota + 1), or 1 byte once
    max_records complete records have been seen, and aborts immediately when the
    first definitive excess byte or extra-record delimiter arrives (no EOF wait).
    """
    dataset_id = manifest["dataset_id"]
    input_hasher = hashlib.sha256()
    total_bytes = 0
    attempt_count = 0

    # Current record state
    in_record = False
    held_cr = False
    oversized = False
    rec_len = 0
    line_hasher = hashlib.sha256()
    line_buf = bytearray()

    attempt_records: list[dict[str, Any]] = []
    valid_groups: dict[str, list[tuple[int, tuple[Any, ...], str, int]]] = {}

    def _finish_record() -> None:
        nonlocal attempt_count, in_record, held_cr, oversized, rec_len, line_hasher, line_buf
        raw_sha = line_hasher.hexdigest()
        if oversized or rec_len > LINE_MAX_BYTES:
            attempt_records.append({
                "raw_line_sha256": raw_sha,
                "disposition": "INVALID",
                "reason": "LINE_TOO_LARGE",
                "event_id": None,
            })
        else:
            reason, bc, ph, start_us = _validate_row(bytes(line_buf), dataset_id)
            if reason is not None:
                attempt_records.append({
                    "raw_line_sha256": raw_sha,
                    "disposition": "INVALID",
                    "reason": reason,
                    "event_id": None,
                })
            else:
                assert bc is not None and ph is not None
                eid = bc[4]
                valid_groups.setdefault(eid, []).append((attempt_count, bc, ph, start_us))
                attempt_records.append({
                    "raw_line_sha256": raw_sha,
                    "disposition": "PENDING",
                    "reason": None,
                    "event_id": eid,
                })
        attempt_count += 1
        in_record = False
        held_cr = False
        oversized = False
        rec_len = 0
        line_hasher = hashlib.sha256()
        line_buf.clear()

    def _feed_content_bytes(seg: bytes) -> None:
        nonlocal held_cr, oversized, rec_len
        if not seg:
            return
        if held_cr:
            held_cr = False
            rec_len += 1
            line_hasher.update(b"\r")
            if rec_len <= LINE_MAX_BYTES:
                line_buf.append(0x0D)
            else:
                oversized = True
                line_buf.clear()
        rec_len += len(seg)
        line_hasher.update(seg)
        if not oversized:
            if rec_len <= LINE_MAX_BYTES:
                line_buf.extend(seg)
            else:
                oversized = True
                line_buf.clear()

    try:
        # buffering=0 (io.FileIO) returns available bytes immediately without waiting for EOF/full buffer.
        with open(input_path, "rb", buffering=0) as f:
            while True:
                if attempt_count >= max_records and not in_record and not held_cr:
                    want = 1
                else:
                    want = min(65_536, (max_bytes - total_bytes) + 1)
                chunk = f.read(want)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    raise _RunError("RESOURCE_LIMIT")
                input_hasher.update(chunk)

                # Fast path: chunk has neither LF nor CR.
                if b"\n" not in chunk and b"\r" not in chunk:
                    if not in_record:
                        if attempt_count >= max_records:
                            raise _RunError("RESOURCE_LIMIT")
                        in_record = True
                    _feed_content_bytes(chunk)
                    continue

                pos = 0
                clen = len(chunk)
                while pos < clen:
                    nl = chunk.find(b"\n", pos)
                    cr = chunk.find(b"\r", pos)
                    if nl == -1 and cr == -1:
                        if not in_record:
                            if attempt_count >= max_records:
                                raise _RunError("RESOURCE_LIMIT")
                            in_record = True
                        _feed_content_bytes(chunk[pos:])
                        break
                    if cr != -1 and (nl == -1 or cr < nl):
                        if not in_record:
                            if attempt_count >= max_records:
                                raise _RunError("RESOURCE_LIMIT")
                            in_record = True
                        if cr > pos:
                            _feed_content_bytes(chunk[pos:cr])
                        # If a prior CR was held back, it is NOT followed by LF -> emit it.
                        if held_cr:
                            held_cr = False
                            rec_len += 1
                            line_hasher.update(b"\r")
                            if rec_len <= LINE_MAX_BYTES:
                                line_buf.append(0x0D)
                            else:
                                oversized = True
                                line_buf.clear()
                        held_cr = True
                        pos = cr + 1
                    else:
                        # LF at nl
                        if not in_record:
                            if attempt_count >= max_records:
                                raise _RunError("RESOURCE_LIMIT")
                            in_record = True
                        if nl > pos:
                            _feed_content_bytes(chunk[pos:nl])
                        # Drop held CR immediately preceding LF (and drop LF itself).
                        held_cr = False
                        _finish_record()
                        pos = nl + 1

            # EOF: flush unterminated final record (retaining any trailing CR as content).
            if in_record or held_cr:
                if held_cr:
                    held_cr = False
                    rec_len += 1
                    line_hasher.update(b"\r")
                    if rec_len <= LINE_MAX_BYTES:
                        line_buf.append(0x0D)
                    else:
                        oversized = True
                        line_buf.clear()
                _finish_record()
    except OSError as exc:
        raise _RunError("INPUT_IO") from exc

    return input_hasher.hexdigest(), attempt_records, valid_groups


# --- Output serialization (streaming for large results) ---

def _iter_result_json(
    dataset_id: str,
    status: str,
    certified: bool,
    manifest_sha: str,
    input_sha: str,
    input_matched: bool,
    counts: dict[str, str],
    attempts_out: list[dict[str, Any]],
    missing: list[str],
    unexpected: list[str],
    mismatches: list[str],
    out_of_range: list[str],
    conflicts: list[dict[str, Any]],
    aggregates: list[dict[str, Any]] | None,
) -> Any:
    header = {
        "result_version": 1,
        "dataset_id": dataset_id,
        "status": status,
        "certified": certified,
        "snapshot": {"manifest_sha256": manifest_sha, "input_sha256": input_sha},
        "run_error_reason": None,
    }
    yield json.dumps(header, separators=(",", ":"), ensure_ascii=True)[:-1].encode("ascii")
    yield b',"reconciliation":'
    yield (
        f'{{"input_sha256_matched":{"true" if input_matched else "false"},'
        f'"attempt_counts":{json.dumps(counts, separators=(",", ":"), ensure_ascii=True)},'
        f'"attempts":['
    ).encode("ascii")
    for idx, att in enumerate(attempts_out):
        if idx > 0:
            yield b","
        yield json.dumps(att, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    yield (
        f'],"missing_logical_ids":{json.dumps(missing, separators=(",", ":"), ensure_ascii=True)},'
        f'"unexpected_logical_ids":{json.dumps(unexpected, separators=(",", ":"), ensure_ascii=True)},'
        f'"logical_content_mismatches":{json.dumps(mismatches, separators=(",", ":"), ensure_ascii=True)},'
        f'"out_of_range_logical_ids":{json.dumps(out_of_range, separators=(",", ":"), ensure_ascii=True)},'
        f'"conflicts":{json.dumps(conflicts, separators=(",", ":"), ensure_ascii=True)}}}'
    ).encode("ascii")
    if aggregates is None:
        yield b',"aggregates":null}'
    else:
        yield b',"aggregates":['
        for idx, b in enumerate(aggregates):
            if idx > 0:
                yield b","
            yield json.dumps(b, separators=(",", ":"), ensure_ascii=True).encode("ascii")
        yield b"]}"


def _compute_aggregates(manifest: dict[str, Any], canonical_events: dict[str, tuple[tuple[Any, ...], str, int]]) -> list[dict[str, Any]]:
    ws_us = manifest["window_start_us"]
    win_us = manifest["window_us"]
    wcount = manifest["window_count"]
    # Store lists only for buckets that receive samples; keep empty buckets tiny.
    obs = [0] * wcount
    bsum = [0] * wcount
    ssum = [0] * wcount
    lsum = [0] * wcount
    samples: dict[int, list[int]] = {}
    for bc, _ph, start_us in canonical_events.values():
        b_start = (start_us // win_us) * win_us
        idx = (b_start - ws_us) // win_us
        obs[idx] += 1
        bsum[idx] += bc[9]
        ssum[idx] += bc[10]
        lsum[idx] += bc[11]
        lat = bc[12]
        if lat is not None:
            samples.setdefault(idx, []).append(lat)
    out: list[dict[str, Any]] = []
    for i in range(wcount):
        s_us = ws_us + i * win_us
        e_us = s_us + win_us
        lats = samples.get(i)
        if lats:
            lats.sort()
            n = len(lats)
            lat_sum = sum(lats)
            mean_obj: dict[str, str] | None = {"numerator": str(lat_sum), "denominator": str(n)}
            p95: str | None = str(lats[((95 * n + 99) // 100) - 1])
            p99: str | None = str(lats[((99 * n + 99) // 100) - 1])
        else:
            n = 0
            lat_sum = 0
            mean_obj = None
            p95 = None
            p99 = None
        loss_obj: dict[str, str] | None = (
            None if ssum[i] == 0 else {"numerator": str(lsum[i]), "denominator": str(ssum[i])}
        )
        out.append({
            "window_start": _format_ts_us(s_us),
            "window_end": _format_ts_us(e_us),
            "coverage": "complete",
            "observation_count": str(obs[i]),
            "bytes_sum": str(bsum[i]),
            "packets_sent_sum": str(ssum[i]),
            "packets_lost_sum": str(lsum[i]),
            "packet_loss": loss_obj,
            "sample_count": str(n),
            "latency_sum_us": str(lat_sum),
            "latency_mean_us": mean_obj,
            "latency_p95_us": p95,
            "latency_p99_us": p99,
        })
    return out


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    manifest_path, input_path = _parse_args(argv)

    # Step 1: bounded manifest read & full E01 validation (never opens input first!)
    try:
        manifest_raw, manifest_sha = _read_bounded_manifest(manifest_path)
    except _RunError as exc:
        _emit_run_error(exc.reason, None, None, None)

    try:
        manifest = _validate_manifest(manifest_raw)
    except _ManifestError as exc:
        _emit_run_error(exc.reason, manifest_sha, None, None)
    del manifest_raw

    dataset_id = manifest["dataset_id"]

    # Step 2: streaming binary input read & row validation
    try:
        input_sha, attempt_records, valid_groups = _process_input(input_path, manifest)
    except _RunError as exc:
        _emit_run_error(exc.reason, manifest_sha, None, dataset_id)

    # Step 3: global grouping, conflicts, out-of-range, reconciliation
    ws_us = manifest["window_start_us"]
    we_us = manifest["window_end_us"]
    actual_canonical: dict[str, tuple[tuple[Any, ...], str, int]] = {}
    conflicts: list[dict[str, Any]] = []
    out_of_range_set: set[str] = set()

    for eid, entries in valid_groups.items():
        distinct_bc = {bc for (_di, bc, _ph, _sus) in entries}
        for _di, _bc, _ph, sus in entries:
            if sus < ws_us or sus >= we_us:
                out_of_range_set.add(eid)
        if len(distinct_bc) > 1:
            for di, _bc, _ph, _sus in entries:
                attempt_records[di]["disposition"] = "CONFLICT"
            hashes = sorted({ph for (_di, _bc, ph, _sus) in entries})
            conflicts.append({"event_id": eid, "payload_hashes": hashes})
        else:
            entries.sort(key=lambda t: t[0])
            first_di, first_bc, first_ph, first_sus = entries[0]
            attempt_records[first_di]["disposition"] = "VALID"
            for dup_di, _bc, _ph, _sus in entries[1:]:
                attempt_records[dup_di]["disposition"] = "DUPLICATE"
            actual_canonical[eid] = (first_bc, first_ph, first_sus)

    conflicts.sort(key=lambda x: x["event_id"])
    out_of_range = sorted(out_of_range_set)

    # Attempt counts
    vc = dc = cc = invc = 0
    for rec in attempt_records:
        d = rec["disposition"]
        if d == "VALID":
            vc += 1
        elif d == "DUPLICATE":
            dc += 1
        elif d == "CONFLICT":
            cc += 1
        elif d == "INVALID":
            invc += 1
    counts = {
        "total": str(len(attempt_records)),
        "valid": str(vc),
        "duplicate": str(dc),
        "conflict": str(cc),
        "invalid": str(invc),
    }

    exp_attempts = manifest["expected_attempts"]
    all_indices = sorted(set(exp_attempts.keys()) | set(range(len(attempt_records))))
    attempts_out: list[dict[str, Any]] = []
    all_attempts_matched = True
    for idx in all_indices:
        e_side = exp_attempts.get(idx)
        a_side = attempt_records[idx] if idx < len(attempt_records) else None
        matched = (e_side is not None and a_side is not None and e_side == a_side)
        if not matched:
            all_attempts_matched = False
        attempts_out.append({
            "delivery_index": str(idx),
            "expected": e_side,
            "actual": a_side,
            "matched": matched,
        })

    exp_logical = manifest["expected_logical"]
    exp_ids = set(exp_logical.keys())
    act_ids = set(actual_canonical.keys())
    missing = sorted(exp_ids - act_ids)
    unexpected = sorted(act_ids - exp_ids)
    mismatches = sorted(
        eid for eid in (exp_ids & act_ids)
        if actual_canonical[eid][0] != exp_logical[eid][0]
        or actual_canonical[eid][1] != exp_logical[eid][1]
    )

    input_matched = (input_sha == manifest["input_sha256"])

    # Step 4: status priority (conflicted > incomplete > complete)
    if conflicts:
        status = "conflicted"
        certified = False
        aggregates: list[dict[str, Any]] | None = None
        exit_code = 2
    elif (
        not input_matched
        or not all_attempts_matched
        or missing
        or unexpected
        or mismatches
        or out_of_range
    ):
        status = "incomplete"
        certified = False
        aggregates = None
        exit_code = 3
    else:
        status = "complete"
        certified = True
        aggregates = _compute_aggregates(manifest, actual_canonical)
        exit_code = 0

    _emit_stdout_and_exit(
        _iter_result_json(
            dataset_id, status, certified, manifest_sha, input_sha,
            input_matched, counts, attempts_out, missing, unexpected,
            mismatches, out_of_range, conflicts, aggregates,
        ),
        exit_code,
    )


if __name__ == "__main__":
    raise SystemExit(main())
