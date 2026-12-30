#!/usr/bin/env python3
"""Deterministic chunk-written recipe builders for NetworkPulse M1.

Every recipe writes files in chunks (never buffering 128-256 MiB in memory) and
produces identical bytes across repeated runs (Brief §6.1 A7b, §10.2).
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from typing import Any

HARNESS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(HARNESS_DIR, "..", ".."))
REFGEN_PY = os.path.join(REPO_ROOT, "tests", "reference", "refgen.py")
PYTHON_BIN = "/opt/homebrew/bin/python3.14"

EMPTY_SHA = hashlib.sha256(b"").hexdigest()
WIN_START = "2026-01-01T12:00:00.000000Z"
WIN_END = "2026-01-01T12:01:00.000000Z"
WIN_US = "60000000"

MIB = 1024 * 1024
INPUT_256MIB = 256 * MIB
MANIFEST_128MIB = 128 * MIB
X_1MIB = b"x" * MIB
SPACE_1MIB = b" " * MIB
SHORT_X_SHA = hashlib.sha256(b"x").hexdigest()
EMPTY_LINE_SHA = EMPTY_SHA

# Conservative declared upper-bound sizes (bytes) checked before building (Brief §10.2).
ESTIMATED_BYTES: dict[str, int] = {
    "v01-03-gen-repeat": 1 * MIB,
    "v01-06-gen-namespace-only": 1 * MIB,
    "v01-07-gen-node-10000": 20 * MIB,
    "v08-08-cap-after-conflict": 2 * MIB,
    "v16-03-100k-valid": 220 * MIB,
    "v16-04-100001-records": 2 * MIB,
    "v16-05-extra-lf": 2 * MIB,
    "v16-05-final-lf-result": 120 * MIB,
    "v16-06-input-256mib": 280 * MIB,
    "v16-07-input-256mib-plus-1": 280 * MIB,
    "v16-08-manifest-128mib": 140 * MIB,
    "v16-09-manifest-128mib-plus-1": 140 * MIB,
    "v16-10-attempts-100001": 30 * MIB,
    "v16-11-logical-100001": 80 * MIB,
    "v16-12-escaped-attempts-100001": 30 * MIB,
    "v16-13-logical-num-attempts-100001": 30 * MIB,
    "v16-14-windows-100000": 80 * MIB,
    "v16-21-missing-manifest": 64 * 1024,
    "v16-21-missing-input": 64 * 1024,
    "v16-27-stdout-closes-midway": 80 * MIB,
}

ALL_RECIPES = tuple(sorted(ESTIMATED_BYTES.keys()))


def estimated_bytes(name: str) -> int:
    if name not in ESTIMATED_BYTES:
        raise ValueError(f"unknown recipe: {name}")
    return ESTIMATED_BYTES[name]


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _sha_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(MIB)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _write_repeated(path: str, chunk: bytes, total_size: int) -> str:
    h = hashlib.sha256()
    written = 0
    clen = len(chunk)
    with open(path, "wb") as f:
        while written < total_size:
            take = min(clen, total_size - written)
            seg = chunk if take == clen else chunk[:take]
            f.write(seg)
            h.update(seg)
            written += take
    return h.hexdigest()


def _run_error_canonical(ds: str | None, mf_sha: str | None, in_sha: str | None, reason: str) -> bytes:
    obj = {
        "aggregates": None,
        "certified": False,
        "dataset_id": ds,
        "reconciliation": None,
        "result_version": 1,
        "run_error_reason": reason,
        "snapshot": {"input_sha256": in_sha, "manifest_sha256": mf_sha},
        "status": "run_error",
    }
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def _write_run_error(path: str, ds: str | None, mf_sha: str | None, in_sha: str | None, reason: str) -> None:
    with open(path, "wb") as f:
        f.write(_run_error_canonical(ds, mf_sha, in_sha, reason))


def _curated_empty_manifest(ds: str, in_sha: str, win_us: str = WIN_US, win_start: str = WIN_START, win_end: str = WIN_END) -> bytes:
    obj = {
        "manifest_version": 1,
        "dataset_id": ds,
        "generator_version": None,
        "seed": None,
        "base_time": None,
        "generator_config": None,
        "profile": "curated",
        "input_sha256": in_sha,
        "window_us": win_us,
        "window_start": win_start,
        "window_end": win_end,
        "expected_logical": [],
        "expected_attempts": [],
    }
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=True).encode("ascii") + b"\n"


def _run_refgen(args: list[str]) -> None:
    proc = subprocess.run([PYTHON_BIN, "-I", "-B", REFGEN_PY, *args], capture_output=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"refgen failed ({proc.returncode}): {proc.stderr!r}")


def _write_attempts_100001_manifest(path: str, top_key: str, logical_expr: bytes) -> str:
    h = hashlib.sha256()
    prefix = (
        b'{"manifest_version":1,"dataset_id":"v16-att100k-v1","generator_version":null,'
        b'"seed":null,"base_time":null,"generator_config":null,"profile":"curated",'
        b'"input_sha256":"' + EMPTY_SHA.encode("ascii") + b'",'
        b'"window_us":"60000000","window_start":"2026-01-01T12:00:00.000000Z",'
        b'"window_end":"2026-01-01T12:01:00.000000Z",'
        b'"expected_logical":' + logical_expr + b',"' + top_key.encode("ascii") + b'":['
    )
    with open(path, "wb") as f:
        f.write(prefix)
        h.update(prefix)
        # Item 0 intentionally omits raw_line_sha256 (E01 control a)
        item0 = b'{"delivery_index":"0","expected_disposition":"INVALID","expected_reason":"INVALID_JSON","event_id":null}'
        f.write(item0)
        h.update(item0)
        buf = bytearray()
        for i in range(1, 100_001):
            buf.extend(
                f',{{"delivery_index":"{i}","raw_line_sha256":"{EMPTY_LINE_SHA}","expected_disposition":"INVALID","expected_reason":"INVALID_JSON","event_id":null}}'.encode("ascii")
            )
            if len(buf) >= 262_144:
                f.write(buf)
                h.update(buf)
                buf.clear()
        buf.extend(b"]}\n")
        f.write(buf)
        h.update(buf)
    return h.hexdigest()


def _write_logical_100001_manifest(path: str) -> str:
    h = hashlib.sha256()
    ds = "v16-log100k-v1"
    prefix = (
        f'{{"manifest_version":1,"dataset_id":"{ds}","generator_version":null,'
        f'"seed":null,"base_time":null,"generator_config":null,"profile":"curated",'
        f'"input_sha256":"{EMPTY_SHA}","window_us":"60000000",'
        f'"window_start":"2026-01-01T12:00:00.000000Z","window_end":"2026-01-01T12:01:00.000000Z",'
        f'"expected_logical":['
    ).encode("ascii")
    dummy_hex = "0" * 64
    with open(path, "wb") as f:
        f.write(prefix)
        h.update(prefix)
        buf = bytearray()
        for i in range(100_001):
            if i > 0:
                buf.extend(b",")
            buf.extend(
                f'{{"event_id":"{dummy_hex}","payload_hash":"{dummy_hex}","business_content":{{"schema_version":1,"dataset_id":"{ds}","node_id":"node-0001","stream_id":"interval-v1","source_seq":{i},"event_id":"{dummy_hex}","observed_at":"2026-01-01T12:00:10.000000Z","interval_us":10000000,"region":"region-1","network_domain":"core","bytes_delta":0,"packets_sent":0,"packets_lost":0,"latency_us":null}}}}'.encode("ascii")
            )
            if len(buf) >= 262_144:
                f.write(buf)
                h.update(buf)
                buf.clear()
        buf.extend(b'],"expected_attempts":[]}\n')
        f.write(buf)
        h.update(buf)
    return h.hexdigest()


def _format_ts_sec(days_offset: int, sec_of_day: int) -> str:
    # Base date 2026-01-01 (days_offset in {0, 1})
    day = 1 + days_offset
    hour = sec_of_day // 3600
    rem = sec_of_day % 3600
    minute = rem // 60
    second = rem % 60
    return f"2026-01-{day:02d}T{hour:02d}:{minute:02d}:{second:02d}.000000Z"


def _write_100k_windows_canonical_expected(
    path: str,
    ds: str,
    mf_sha: str,
    in_sha: str,
    bucket0_event: dict[str, Any] | None = None,
    attempts_canon: str = "[]",
    valid_count: int = 0,
) -> None:
    """Write exact canonical expected JSON for 100,000 1-second windows starting 2026-01-01T00:00:00Z."""
    with open(path, "wb") as f:
        f.write(b'{"aggregates":[')
        buf = bytearray()
        for i in range(100_000):
            if i > 0:
                buf.extend(b",")
            d0, s0 = divmod(i, 86_400)
            d1, s1 = divmod(i + 1, 86_400)
            ws = _format_ts_sec(d0, s0)
            we = _format_ts_sec(d1, s1)
            if i == 0 and bucket0_event is not None:
                b = bucket0_event["bytes_delta"]
                ps = bucket0_event["packets_sent"]
                pl = bucket0_event["packets_lost"]
                lat = bucket0_event["latency_us"]
                loss = "null" if ps == 0 else f'{{"denominator":"{ps}","numerator":"{pl}"}}'
                if lat is None:
                    sc, lsum, mean, p95, p99 = "0", "0", "null", "null", "null"
                else:
                    sc, lsum = "1", str(lat)
                    mean = f'{{"denominator":"1","numerator":"{lat}"}}'
                    p95 = p99 = f'"{lat}"'
                buf.extend(
                    f'{{"bytes_sum":"{b}","coverage":"complete","latency_mean_us":{mean},'
                    f'"latency_p95_us":{p95},"latency_p99_us":{p99},"latency_sum_us":"{lsum}",'
                    f'"observation_count":"1","packet_loss":{loss},"packets_lost_sum":"{pl}",'
                    f'"packets_sent_sum":"{ps}","sample_count":"{sc}",'
                    f'"window_end":"{we}","window_start":"{ws}"}}'.encode("ascii")
                )
            else:
                buf.extend(
                    f'{{"bytes_sum":"0","coverage":"complete","latency_mean_us":null,'
                    f'"latency_p95_us":null,"latency_p99_us":null,"latency_sum_us":"0",'
                    f'"observation_count":"0","packet_loss":null,"packets_lost_sum":"0",'
                    f'"packets_sent_sum":"0","sample_count":"0",'
                    f'"window_end":"{we}","window_start":"{ws}"}}'.encode("ascii")
                )
            if len(buf) >= 262_144:
                f.write(buf)
                buf.clear()
        f.write(buf)
        tail = (
            f'],"certified":true,"dataset_id":"{ds}","reconciliation":'
            f'{{"attempt_counts":{{"conflict":"0","duplicate":"0","invalid":"0","total":"{valid_count}","valid":"{valid_count}"}},'
            f'"attempts":{attempts_canon},"conflicts":[],"input_sha256_matched":true,'
            f'"logical_content_mismatches":[],"missing_logical_ids":[],'
            f'"out_of_range_logical_ids":[],"unexpected_logical_ids":[]}},'
            f'"result_version":1,"run_error_reason":null,'
            f'"snapshot":{{"input_sha256":"{in_sha}","manifest_sha256":"{mf_sha}"}},"status":"complete"}}'
        ).encode("ascii")
        f.write(tail)


def _write_v16_03_expected_canonical(path: str, mf_path: str, in_path: str, ds: str, mf_sha: str, in_sha: str) -> None:
    """Compute exact canonical expected JSON for V16-03 directly from Spec §1/§6 rules."""
    # Recompute exact bucket sums and attempts from the normal-grid input lines.
    import sys as _sys
    ref_dir = os.path.join(REPO_ROOT, "tests", "reference")
    if ref_dir not in _sys.path:
        _sys.path.insert(0, ref_dir)
    import refgen  # noqa: E402

    ws_us = refgen.parse_timestamp_us(b"2026-01-01T00:00:00.000000Z")
    win_us = 3600 * 1_000_000
    obs = [0, 0, 0]
    bsum = [0, 0, 0]
    ssum = [0, 0, 0]
    lsum = [0, 0, 0]
    lats: list[list[int]] = [[], [], []]

    att_tmp = path + ".att.tmp"
    try:
        with open(in_path, "rb") as fin, open(att_tmp, "wb") as fatt:
            buf = bytearray()
            for idx, raw_nl in enumerate(fin):
                raw = raw_nl[:-1]
                rsha = _sha(raw)
                ev = json.loads(raw.decode("ascii"))
                eid = ev["event_id"]
                t_us = refgen.parse_timestamp_us(ev["observed_at"].encode("ascii")) - ev["interval_us"]
                bidx = (t_us - ws_us) // win_us
                obs[bidx] += 1
                bsum[bidx] += ev["bytes_delta"]
                ssum[bidx] += ev["packets_sent"]
                lsum[bidx] += ev["packets_lost"]
                if ev["latency_us"] is not None:
                    lats[bidx].append(ev["latency_us"])
                side = (
                    f'{{"disposition":"VALID","event_id":"{eid}",'
                    f'"raw_line_sha256":"{rsha}","reason":null}}'
                )
                if idx > 0:
                    buf.extend(b",")
                buf.extend(
                    f'{{"actual":{side},"delivery_index":"{idx}","expected":{side},"matched":true}}'.encode("ascii")
                )
                if len(buf) >= 262_144:
                    fatt.write(buf)
                    buf.clear()
            fatt.write(buf)

        agg_objs = []
        for i in range(3):
            sl = sorted(lats[i])
            n = len(sl)
            lat_sum = sum(sl)
            loss = None if ssum[i] == 0 else {"denominator": str(ssum[i]), "numerator": str(lsum[i])}
            mean = None if n == 0 else {"denominator": str(n), "numerator": str(lat_sum)}
            p95 = None if n == 0 else str(sl[((95 * n + 99) // 100) - 1])
            p99 = None if n == 0 else str(sl[((99 * n + 99) // 100) - 1])
            agg_objs.append({
                "bytes_sum": str(bsum[i]),
                "coverage": "complete",
                "latency_mean_us": mean,
                "latency_p95_us": p95,
                "latency_p99_us": p99,
                "latency_sum_us": str(lat_sum),
                "observation_count": str(obs[i]),
                "packet_loss": loss,
                "packets_lost_sum": str(lsum[i]),
                "packets_sent_sum": str(ssum[i]),
                "sample_count": str(n),
                "window_end": refgen.format_timestamp_us(ws_us + (i + 1) * win_us),
                "window_start": refgen.format_timestamp_us(ws_us + i * win_us),
            })
        aggs_bytes = json.dumps(agg_objs, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")
        with open(path, "wb") as fout, open(att_tmp, "rb") as fatt:
            fout.write(b'{"aggregates":')
            fout.write(aggs_bytes)
            fout.write(
                f',"certified":true,"dataset_id":"{ds}","reconciliation":'
                f'{{"attempt_counts":{{"conflict":"0","duplicate":"0","invalid":"0","total":"100000","valid":"100000"}},"attempts":['.encode("ascii")
            )
            while True:
                chunk = fatt.read(MIB)
                if not chunk:
                    break
                fout.write(chunk)
            fout.write(
                f'],"conflicts":[],"input_sha256_matched":true,"logical_content_mismatches":[],'
                f'"missing_logical_ids":[],"out_of_range_logical_ids":[],"unexpected_logical_ids":[]}},'
                f'"result_version":1,"run_error_reason":null,'
                f'"snapshot":{{"input_sha256":"{in_sha}","manifest_sha256":"{mf_sha}"}},"status":"complete"}}'.encode("ascii")
            )
    finally:
        if os.path.exists(att_tmp):
            os.unlink(att_tmp)


def build_recipe(name: str, dest_dir: str) -> dict[str, str]:
    """Build named recipe into dest_dir and return logical_name -> path mapping."""
    os.makedirs(dest_dir, exist_ok=True)
    in_path = os.path.join(dest_dir, "input.jsonl")
    mf_path = os.path.join(dest_dir, "manifest.json")
    exp_path = os.path.join(dest_dir, "expected.json")

    if name == "v01-03-gen-repeat":
        _run_refgen([
            "--dataset-id", "golden-gen-v2", "--seed", "42",
            "--base-time", "2026-01-01T12:00:00.000000Z",
            "--node-count", "2", "--observations-per-node", "3",
            "--interval-us", "10000000", "--region", "region-1", "--network-domain", "core",
            "--window-us", "20000000", "--window-start", WIN_START, "--window-end", "2026-01-01T12:00:40.000000Z",
            "--out-input", in_path, "--out-manifest", mf_path,
        ])
        return {"input": in_path, "manifest": mf_path}

    if name == "v01-06-gen-namespace-only":
        _run_refgen([
            "--dataset-id", "golden-gen-v2-ns2", "--seed", "42",
            "--base-time", "2026-01-01T12:00:00.000000Z",
            "--node-count", "2", "--observations-per-node", "3",
            "--interval-us", "10000000", "--region", "region-1", "--network-domain", "core",
            "--window-us", "20000000", "--window-start", WIN_START, "--window-end", "2026-01-01T12:00:40.000000Z",
            "--out-input", in_path, "--out-manifest", mf_path,
        ])
        return {"input": in_path, "manifest": mf_path}

    if name == "v01-07-gen-node-10000":
        _run_refgen([
            "--dataset-id", "gen-node-10000", "--seed", "42",
            "--base-time", "2026-01-01T12:00:00.000000Z",
            "--node-count", "10000", "--observations-per-node", "1",
            "--interval-us", "10000000", "--region", "region-1", "--network-domain", "core",
            "--window-us", "60000000", "--window-start", WIN_START, "--window-end", WIN_END,
            "--out-input", in_path, "--out-manifest", mf_path,
        ])
        return {"input": in_path, "manifest": mf_path}

    if name == "v08-08-cap-after-conflict":
        ds = "v08-08-v1"
        eid = _sha(f"np-id-v1|{ds}|node-A|interval-v1|0".encode("ascii"))
        x_ev = {"schema_version": 1, "dataset_id": ds, "node_id": "node-A", "stream_id": "interval-v1", "source_seq": 0, "event_id": eid, "observed_at": "2026-01-01T12:00:10.000000Z", "interval_us": 10_000_000, "region": "region-1", "network_domain": "core", "bytes_delta": 10, "packets_sent": 1, "packets_lost": 0, "latency_us": 5}
        y_ev = dict(x_ev, bytes_delta=20)
        rx = json.dumps(x_ev, separators=(",", ":")).encode("ascii")
        ry = json.dumps(y_ev, separators=(",", ":")).encode("ascii")
        in_h = hashlib.sha256()
        with open(in_path, "wb") as f:
            head = rx + b"\n" + ry + b"\n"
            f.write(head); in_h.update(head)
            chunk = b"x\n" * 1000
            rem = 99_999
            while rem > 0:
                take = min(1000, rem)
                seg = chunk if take == 1000 else b"x\n" * take
                f.write(seg); in_h.update(seg)
                rem -= take
        mf = json.dumps({
            "manifest_version": 1, "dataset_id": ds, "generator_version": None, "seed": None,
            "base_time": None, "generator_config": None, "profile": "curated",
            "input_sha256": in_h.hexdigest(), "window_us": WIN_US, "window_start": WIN_START, "window_end": WIN_END,
            "expected_logical": [],
            "expected_attempts": [
                {"delivery_index": "0", "raw_line_sha256": _sha(rx), "expected_disposition": "CONFLICT", "expected_reason": None, "event_id": eid},
                {"delivery_index": "1", "raw_line_sha256": _sha(ry), "expected_disposition": "CONFLICT", "expected_reason": None, "event_id": eid},
            ],
        }, separators=(",", ":")).encode("ascii") + b"\n"
        with open(mf_path, "wb") as f:
            f.write(mf)
        _write_run_error(exp_path, ds, _sha(mf), None, "RESOURCE_LIMIT")
        return {"input": in_path, "manifest": mf_path, "expected": exp_path}

    if name == "v16-03-100k-valid":
        ds = "v16-03-normal-v1"
        _run_refgen([
            "--dataset-id", ds, "--seed", "42",
            "--base-time", "2026-01-01T00:00:00.000000Z",
            "--node-count", "100", "--observations-per-node", "1000",
            "--interval-us", "10000000", "--region", "region-1", "--network-domain", "core",
            "--window-us", "3600000000", "--window-start", "2026-01-01T00:00:00.000000Z",
            "--window-end", "2026-01-01T03:00:00.000000Z",
            "--out-input", in_path, "--out-manifest", mf_path,
        ])
        mf_sha = _sha_file(mf_path)
        in_sha = _sha_file(in_path)
        _write_v16_03_expected_canonical(exp_path, mf_path, in_path, ds, mf_sha, in_sha)
        return {"input": in_path, "manifest": mf_path, "expected": exp_path}

    if name == "v16-04-100001-records":
        ds = "v16-04-v1"
        in_sha = _write_repeated(in_path, b"x\n" * 1000, 100_001 * 2)
        mf = _curated_empty_manifest(ds, in_sha)
        with open(mf_path, "wb") as f:
            f.write(mf)
        _write_run_error(exp_path, ds, _sha(mf), None, "RESOURCE_LIMIT")
        return {"input": in_path, "manifest": mf_path, "expected": exp_path}

    if name == "v16-05-extra-lf":
        ds = "v16-05-extralf-v1"
        in_h = hashlib.sha256()
        with open(in_path, "wb") as f:
            chunk = b"x\n" * 1000
            for _ in range(100):
                f.write(chunk); in_h.update(chunk)
            f.write(b"\n"); in_h.update(b"\n")
        mf = _curated_empty_manifest(ds, in_h.hexdigest())
        with open(mf_path, "wb") as f:
            f.write(mf)
        _write_run_error(exp_path, ds, _sha(mf), None, "RESOURCE_LIMIT")
        return {"input": in_path, "manifest": mf_path, "expected": exp_path}

    if name == "v16-05-final-lf-result":
        ds = "v16-05-result-v1"
        in_sha = _write_repeated(in_path, b"x\n" * 1000, 100_000 * 2)
        mf_h = hashlib.sha256()
        with open(mf_path, "wb") as f:
            hdr = (
                f'{{"manifest_version":1,"dataset_id":"{ds}","generator_version":null,'
                f'"seed":null,"base_time":null,"generator_config":null,"profile":"curated",'
                f'"input_sha256":"{in_sha}","window_us":"{WIN_US}",'
                f'"window_start":"{WIN_START}","window_end":"{WIN_END}",'
                f'"expected_logical":[],"expected_attempts":['
            ).encode("ascii")
            f.write(hdr); mf_h.update(hdr)
            buf = bytearray()
            for i in range(100_000):
                if i > 0:
                    buf.extend(b",")
                buf.extend(
                    f'{{"delivery_index":"{i}","raw_line_sha256":"{SHORT_X_SHA}","expected_disposition":"INVALID","expected_reason":"INVALID_JSON","event_id":null}}'.encode("ascii")
                )
                if len(buf) >= 262_144:
                    f.write(buf); mf_h.update(buf); buf.clear()
            buf.extend(b"]}\n")
            f.write(buf); mf_h.update(buf)
        mf_sha = mf_h.hexdigest()
        side = f'{{"disposition":"INVALID","event_id":null,"raw_line_sha256":"{SHORT_X_SHA}","reason":"INVALID_JSON"}}'
        with open(exp_path, "wb") as f:
            f.write(
                f'{{"aggregates":[{{"bytes_sum":"0","coverage":"complete","latency_mean_us":null,'
                f'"latency_p95_us":null,"latency_p99_us":null,"latency_sum_us":"0",'
                f'"observation_count":"0","packet_loss":null,"packets_lost_sum":"0",'
                f'"packets_sent_sum":"0","sample_count":"0","window_end":"{WIN_END}",'
                f'"window_start":"{WIN_START}"}}],"certified":true,"dataset_id":"{ds}",'
                f'"reconciliation":{{"attempt_counts":{{"conflict":"0","duplicate":"0","invalid":"100000","total":"100000","valid":"0"}},"attempts":['.encode("ascii")
            )
            buf = bytearray()
            for i in range(100_000):
                if i > 0:
                    buf.extend(b",")
                buf.extend(f'{{"actual":{side},"delivery_index":"{i}","expected":{side},"matched":true}}'.encode("ascii"))
                if len(buf) >= 262_144:
                    f.write(buf); buf.clear()
            f.write(buf)
            f.write(
                f'],"conflicts":[],"input_sha256_matched":true,"logical_content_mismatches":[],'
                f'"missing_logical_ids":[],"out_of_range_logical_ids":[],"unexpected_logical_ids":[]}},'
                f'"result_version":1,"run_error_reason":null,'
                f'"snapshot":{{"input_sha256":"{in_sha}","manifest_sha256":"{mf_sha}"}},"status":"complete"}}'.encode("ascii")
            )
        return {"input": in_path, "manifest": mf_path, "expected": exp_path}

    if name == "v16-06-input-256mib":
        ds = "v16-06-v1"
        in_sha = _write_repeated(in_path, X_1MIB, INPUT_256MIB)
        mf = json.dumps({
            "manifest_version": 1, "dataset_id": ds, "generator_version": None, "seed": None,
            "base_time": None, "generator_config": None, "profile": "curated",
            "input_sha256": in_sha, "window_us": WIN_US, "window_start": WIN_START, "window_end": WIN_END,
            "expected_logical": [],
            "expected_attempts": [{"delivery_index": "0", "raw_line_sha256": in_sha, "expected_disposition": "INVALID", "expected_reason": "LINE_TOO_LARGE", "event_id": None}],
        }, separators=(",", ":")).encode("ascii") + b"\n"
        with open(mf_path, "wb") as f:
            f.write(mf)
        mf_sha = _sha(mf)
        side = {"disposition": "INVALID", "event_id": None, "raw_line_sha256": in_sha, "reason": "LINE_TOO_LARGE"}
        exp = {
            "aggregates": [{
                "bytes_sum": "0", "coverage": "complete", "latency_mean_us": None,
                "latency_p95_us": None, "latency_p99_us": None, "latency_sum_us": "0",
                "observation_count": "0", "packet_loss": None, "packets_lost_sum": "0",
                "packets_sent_sum": "0", "sample_count": "0", "window_end": WIN_END,
                "window_start": WIN_START,
            }],
            "certified": True,
            "dataset_id": ds,
            "reconciliation": {
                "attempt_counts": {"conflict": "0", "duplicate": "0", "invalid": "1", "total": "1", "valid": "0"},
                "attempts": [{"actual": side, "delivery_index": "0", "expected": side, "matched": True}],
                "conflicts": [], "input_sha256_matched": True,
                "logical_content_mismatches": [], "missing_logical_ids": [],
                "out_of_range_logical_ids": [], "unexpected_logical_ids": [],
            },
            "result_version": 1, "run_error_reason": None,
            "snapshot": {"input_sha256": in_sha, "manifest_sha256": mf_sha}, "status": "complete",
        }
        with open(exp_path, "wb") as f:
            f.write(json.dumps(exp, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii"))
        return {"input": in_path, "manifest": mf_path, "expected": exp_path}

    if name == "v16-07-input-256mib-plus-1":
        ds = "v16-07-v1"
        _write_repeated(in_path, X_1MIB, INPUT_256MIB + 1)
        mf = _curated_empty_manifest(ds, EMPTY_SHA)
        with open(mf_path, "wb") as f:
            f.write(mf)
        _write_run_error(exp_path, ds, _sha(mf), None, "RESOURCE_LIMIT")
        return {"input": in_path, "manifest": mf_path, "expected": exp_path}

    if name == "v16-08-manifest-128mib":
        ds = "v16-08-v1"
        with open(in_path, "wb") as f:
            pass
        base = _curated_empty_manifest(ds, EMPTY_SHA)[:-1]  # strip trailing LF
        pad_len = MANIFEST_128MIB - len(base) - 1  # -1 for final LF
        h = hashlib.sha256()
        with open(mf_path, "wb") as f:
            f.write(base); h.update(base)
            rem = pad_len
            while rem > 0:
                take = min(MIB, rem)
                seg = SPACE_1MIB if take == MIB else SPACE_1MIB[:take]
                f.write(seg); h.update(seg)
                rem -= take
            f.write(b"\n"); h.update(b"\n")
        mf_sha = h.hexdigest()
        exp = {
            "aggregates": [{
                "bytes_sum": "0", "coverage": "complete", "latency_mean_us": None,
                "latency_p95_us": None, "latency_p99_us": None, "latency_sum_us": "0",
                "observation_count": "0", "packet_loss": None, "packets_lost_sum": "0",
                "packets_sent_sum": "0", "sample_count": "0", "window_end": WIN_END,
                "window_start": WIN_START,
            }],
            "certified": True, "dataset_id": ds,
            "reconciliation": {
                "attempt_counts": {"conflict": "0", "duplicate": "0", "invalid": "0", "total": "0", "valid": "0"},
                "attempts": [], "conflicts": [], "input_sha256_matched": True,
                "logical_content_mismatches": [], "missing_logical_ids": [],
                "out_of_range_logical_ids": [], "unexpected_logical_ids": [],
            },
            "result_version": 1, "run_error_reason": None,
            "snapshot": {"input_sha256": EMPTY_SHA, "manifest_sha256": mf_sha}, "status": "complete",
        }
        with open(exp_path, "wb") as f:
            f.write(json.dumps(exp, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii"))
        return {"input": in_path, "manifest": mf_path, "expected": exp_path}

    if name == "v16-09-manifest-128mib-plus-1":
        ds = "v16-09-v1"
        with open(in_path, "wb") as f:
            pass
        base = _curated_empty_manifest(ds, EMPTY_SHA)[:-1]
        pad_len = (MANIFEST_128MIB + 1) - len(base) - 1
        with open(mf_path, "wb") as f:
            f.write(base)
            rem = pad_len
            while rem > 0:
                take = min(MIB, rem)
                f.write(SPACE_1MIB if take == MIB else SPACE_1MIB[:take])
                rem -= take
            f.write(b"\n")
        _write_run_error(exp_path, None, None, None, "RESOURCE_LIMIT")
        return {"input": in_path, "manifest": mf_path, "expected": exp_path}

    if name == "v16-10-attempts-100001":
        with open(in_path, "wb") as f:
            pass
        mf_sha = _write_attempts_100001_manifest(mf_path, "expected_attempts", b"[]")
        _write_run_error(exp_path, None, mf_sha, None, "RESOURCE_LIMIT")
        return {"input": in_path, "manifest": mf_path, "expected": exp_path}

    if name == "v16-11-logical-100001":
        with open(in_path, "wb") as f:
            pass
        mf_sha = _write_logical_100001_manifest(mf_path)
        _write_run_error(exp_path, None, mf_sha, None, "RESOURCE_LIMIT")
        return {"input": in_path, "manifest": mf_path, "expected": exp_path}

    if name == "v16-12-escaped-attempts-100001":
        with open(in_path, "wb") as f:
            pass
        mf_sha = _write_attempts_100001_manifest(mf_path, r"expected\u005fattempts", b"[]")
        _write_run_error(exp_path, None, mf_sha, None, "RESOURCE_LIMIT")
        return {"input": in_path, "manifest": mf_path, "expected": exp_path}

    if name == "v16-13-logical-num-attempts-100001":
        with open(in_path, "wb") as f:
            pass
        mf_sha = _write_attempts_100001_manifest(mf_path, "expected_attempts", b"1")
        _write_run_error(exp_path, None, mf_sha, None, "RESOURCE_LIMIT")
        return {"input": in_path, "manifest": mf_path, "expected": exp_path}

    if name == "v16-14-windows-100000":
        ds = "v16-14-v1"
        with open(in_path, "wb") as f:
            pass
        mf = _curated_empty_manifest(ds, EMPTY_SHA, "1000000", "2026-01-01T00:00:00.000000Z", "2026-01-02T03:46:40.000000Z")
        with open(mf_path, "wb") as f:
            f.write(mf)
        _write_100k_windows_canonical_expected(exp_path, ds, _sha(mf), EMPTY_SHA)
        return {"input": in_path, "manifest": mf_path, "expected": exp_path}

    if name == "v16-21-missing-manifest":
        with open(in_path, "wb") as f:
            pass
        _write_run_error(exp_path, None, None, None, "MANIFEST_IO")
        return {"input": in_path, "manifest": mf_path, "expected": exp_path}

    if name == "v16-21-missing-input":
        ds = "v16-21-in-v1"
        mf = _curated_empty_manifest(ds, EMPTY_SHA)
        with open(mf_path, "wb") as f:
            f.write(mf)
        _write_run_error(exp_path, ds, _sha(mf), None, "INPUT_IO")
        return {"input": in_path, "manifest": mf_path, "expected": exp_path}

    if name == "v16-27-stdout-closes-midway":
        ds = "v16-27-v1"
        eid = _sha(f"np-id-v1|{ds}|node-A|interval-v1|0".encode("ascii"))
        ev = {
            "schema_version": 1, "dataset_id": ds, "node_id": "node-A", "stream_id": "interval-v1",
            "source_seq": 0, "event_id": eid, "observed_at": "2026-01-01T00:00:01.000000Z",
            "interval_us": 1_000_000, "region": "np_payload_marker_2b9a6e4f", "network_domain": "core",
            "bytes_delta": 100, "packets_sent": 10, "packets_lost": 1, "latency_us": 10,
        }
        ph = _sha(
            f"np-payload-v1|1|{ds}|node-A|interval-v1|0|{eid}|2026-01-01T00:00:01.000000Z|"
            f"1000000|np_payload_marker_2b9a6e4f|core|100|10|1|10".encode("ascii")
        )
        raw = json.dumps(ev, separators=(",", ":")).encode("ascii")
        inp = raw + b"\n"
        with open(in_path, "wb") as f:
            f.write(inp)
        in_sha = _sha(inp)
        rsha = _sha(raw)
        mf = json.dumps({
            "manifest_version": 1, "dataset_id": ds, "generator_version": None, "seed": None,
            "base_time": None, "generator_config": None, "profile": "curated",
            "input_sha256": in_sha, "window_us": "1000000",
            "window_start": "2026-01-01T00:00:00.000000Z", "window_end": "2026-01-02T03:46:40.000000Z",
            "expected_logical": [{"event_id": eid, "payload_hash": ph, "business_content": ev}],
            "expected_attempts": [{"delivery_index": "0", "raw_line_sha256": rsha, "expected_disposition": "VALID", "expected_reason": None, "event_id": eid}],
        }, separators=(",", ":")).encode("ascii") + b"\n"
        with open(mf_path, "wb") as f:
            f.write(mf)
        side = f'{{"disposition":"VALID","event_id":"{eid}","raw_line_sha256":"{rsha}","reason":null}}'
        att_canon = f'[{{"actual":{side},"delivery_index":"0","expected":{side},"matched":true}}]'
        _write_100k_windows_canonical_expected(exp_path, ds, _sha(mf), in_sha, bucket0_event=ev, attempts_canon=att_canon, valid_count=1)
        return {"input": in_path, "manifest": mf_path, "expected": exp_path}

    raise ValueError(f"unknown recipe: {name}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.stderr.write("usage: recipes.py <name> <dest_dir>\n")
        raise SystemExit(2)
    out = build_recipe(sys.argv[1], sys.argv[2])
    sys.stdout.write(json.dumps(out, sort_keys=True) + "\n")
