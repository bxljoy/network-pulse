"""Strict JSON parser, typed structural comparator, and streaming canonicalizer.

Implements Spec §2 / §6 and Brief §6.5 / §10.2 without relying on Python's
permissive json.loads defaults.
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

MAX_RESULT_DEPTH = 64
MAX_INT_DIGITS = 4300

_WS_RE = re.compile(rb"[ \t\r\n]*")
_ASCII_STR_CHUNK_RE = re.compile(rb'[\x20-\x21\x23-\x5b\x5d-\x7f]+')
_HEX4_RE = re.compile(rb"[0-9A-Fa-f]{4}")
_INT_RE = re.compile(rb"-?(?:0|[1-9][0-9]*)")
_NUM_BAD_FOLLOW_RE = re.compile(rb"[0-9.eE]")

_SIMPLE_ESCAPES = {
    0x22: '"',   # \"
    0x5C: "\\",  # \\
    0x2F: "/",   # \/
    0x62: "\b",  # \b
    0x66: "\f",  # \f
    0x6E: "\n",  # \n
    0x72: "\r",  # \r
    0x74: "\t",  # \t
}


class ResultSyntaxError(ValueError):
    """Raised when evaluator stdout fails strict RFC 8259 / integer-only rules."""


class ResultMismatchError(ValueError):
    """Raised when parsed stdout differs from expected structure or types."""


class _StrictScanner:
    """Byte-level strict JSON scanner rejecting BOM, bad UTF-8, lone surrogates,
    duplicate decoded object keys, floats, exponents, -0, NaN, Infinity,
    and trailing content.
    """

    def __init__(self, data: bytes, max_depth: int = MAX_RESULT_DEPTH) -> None:
        self.data = data
        self.n = len(data)
        self.pos = 0
        self.max_depth = max_depth

    def _skip_ws(self) -> None:
        m = _WS_RE.match(self.data, self.pos)
        if m is not None:
            self.pos = m.end()

    def _expect_byte(self, expected: int, msg: str) -> None:
        if self.pos >= self.n or self.data[self.pos] != expected:
            raise ResultSyntaxError(msg)
        self.pos += 1

    def _decode_utf8_char(self) -> str:
        data = self.data
        pos = self.pos
        b0 = data[pos]
        if b0 < 0x80:
            if b0 < 0x20:
                raise ResultSyntaxError("unescaped control character in string")
            self.pos = pos + 1
            return chr(b0)
        if 0xC2 <= b0 <= 0xDF:
            if pos + 2 > self.n:
                raise ResultSyntaxError("truncated UTF-8 sequence")
            b1 = data[pos + 1]
            if (b1 & 0xC0) != 0x80:
                raise ResultSyntaxError("invalid UTF-8 continuation byte")
            self.pos = pos + 2
            return data[pos : pos + 2].decode("utf-8", "strict")
        if 0xE0 <= b0 <= 0xEF:
            if pos + 3 > self.n:
                raise ResultSyntaxError("truncated UTF-8 sequence")
            b1, b2 = data[pos + 1], data[pos + 2]
            if (b1 & 0xC0) != 0x80 or (b2 & 0xC0) != 0x80:
                raise ResultSyntaxError("invalid UTF-8 continuation byte")
            if b0 == 0xE0 and b1 < 0xA0:
                raise ResultSyntaxError("overlong UTF-8 sequence")
            if b0 == 0xED and b1 >= 0xA0:
                raise ResultSyntaxError("UTF-8 surrogate code point")
            self.pos = pos + 3
            return data[pos : pos + 3].decode("utf-8", "strict")
        if 0xF0 <= b0 <= 0xF4:
            if pos + 4 > self.n:
                raise ResultSyntaxError("truncated UTF-8 sequence")
            b1, b2, b3 = data[pos + 1], data[pos + 2], data[pos + 3]
            if (b1 & 0xC0) != 0x80 or (b2 & 0xC0) != 0x80 or (b3 & 0xC0) != 0x80:
                raise ResultSyntaxError("invalid UTF-8 continuation byte")
            if b0 == 0xF0 and b1 < 0x90:
                raise ResultSyntaxError("overlong UTF-8 sequence")
            if b0 == 0xF4 and b1 > 0x8F:
                raise ResultSyntaxError("UTF-8 code point out of range")
            self.pos = pos + 4
            return data[pos : pos + 4].decode("utf-8", "strict")
        raise ResultSyntaxError("invalid UTF-8 lead byte")

    def _parse_hex4(self) -> int:
        if self.pos + 4 > self.n:
            raise ResultSyntaxError("truncated unicode escape")
        chunk = self.data[self.pos : self.pos + 4]
        if _HEX4_RE.fullmatch(chunk) is None:
            raise ResultSyntaxError("invalid unicode escape hex")
        self.pos += 4
        return int(chunk, 16)

    def _parse_string(self) -> str:
        self._expect_byte(0x22, "expected string opening quote")
        parts: list[str] = []
        data = self.data
        n = self.n
        while self.pos < n:
            m = _ASCII_STR_CHUNK_RE.match(data, self.pos)
            if m is not None:
                parts.append(m.group(0).decode("ascii"))
                self.pos = m.end()
                if self.pos >= n:
                    break
            b = data[self.pos]
            if b == 0x22:  # closing quote
                self.pos += 1
                return "".join(parts)
            if b == 0x5C:  # backslash escape
                self.pos += 1
                if self.pos >= n:
                    raise ResultSyntaxError("truncated escape sequence")
                esc = data[self.pos]
                self.pos += 1
                simple = _SIMPLE_ESCAPES.get(esc)
                if simple is not None:
                    parts.append(simple)
                elif esc == 0x75:  # \uXXXX
                    code = self._parse_hex4()
                    if 0xD800 <= code <= 0xDBFF:
                        if self.pos + 2 > n or data[self.pos] != 0x5C or data[self.pos + 1] != 0x75:
                            raise ResultSyntaxError("lone high surrogate")
                        self.pos += 2
                        low = self._parse_hex4()
                        if not (0xDC00 <= low <= 0xDFFF):
                            raise ResultSyntaxError("invalid low surrogate")
                        cp = 0x10000 + ((code - 0xD800) << 10) + (low - 0xDC00)
                        parts.append(chr(cp))
                    elif 0xDC00 <= code <= 0xDFFF:
                        raise ResultSyntaxError("lone low surrogate")
                    else:
                        parts.append(chr(code))
                else:
                    raise ResultSyntaxError("invalid escape character")
            else:
                parts.append(self._decode_utf8_char())
        raise ResultSyntaxError("unterminated string")

    def _parse_number_token(self) -> bytes:
        m = _INT_RE.match(self.data, self.pos)
        if m is None:
            raise ResultSyntaxError("invalid number syntax")
        tok = m.group(0)
        end = m.end()
        if end < self.n and _NUM_BAD_FOLLOW_RE.match(self.data, end) is not None:
            raise ResultSyntaxError("non-integer number or leading zero")
        if tok == b"-0":
            raise ResultSyntaxError("negative zero is not permitted")
        digit_len = len(tok) - (1 if tok.startswith(b"-") else 0)
        if digit_len > MAX_INT_DIGITS:
            raise ResultSyntaxError("integer exceeds maximum digit count")
        self.pos = end
        return tok

    def _parse_value(self, depth: int) -> Any:
        if self.pos >= self.n:
            raise ResultSyntaxError("unexpected end of JSON input")
        b = self.data[self.pos]
        if b == 0x7B:  # {
            return self._parse_object(depth + 1)
        if b == 0x5B:  # [
            return self._parse_array(depth + 1)
        if b == 0x22:  # "
            return self._parse_string()
        if b == 0x74:  # true
            if self.data[self.pos : self.pos + 4] == b"true":
                self.pos += 4
                return True
            raise ResultSyntaxError("invalid literal")
        if b == 0x66:  # false
            if self.data[self.pos : self.pos + 5] == b"false":
                self.pos += 5
                return False
            raise ResultSyntaxError("invalid literal")
        if b == 0x6E:  # null
            if self.data[self.pos : self.pos + 4] == b"null":
                self.pos += 4
                return None
            raise ResultSyntaxError("invalid literal")
        if b == 0x2D or (0x30 <= b <= 0x39):
            return int(self._parse_number_token())
        raise ResultSyntaxError("unexpected token")

    def _parse_object(self, depth: int) -> dict[str, Any]:
        if depth > self.max_depth:
            raise ResultSyntaxError("JSON nesting depth exceeded")
        self.pos += 1  # consume '{'
        self._skip_ws()
        obj: dict[str, Any] = {}
        if self.pos < self.n and self.data[self.pos] == 0x7D:
            self.pos += 1
            return obj
        while True:
            self._skip_ws()
            key = self._parse_string()
            if key in obj:
                raise ResultSyntaxError("duplicate decoded object key")
            self._skip_ws()
            self._expect_byte(0x3A, "expected ':' after object key")
            self._skip_ws()
            obj[key] = self._parse_value(depth)
            self._skip_ws()
            if self.pos >= self.n:
                raise ResultSyntaxError("unterminated object")
            sep = self.data[self.pos]
            if sep == 0x7D:
                self.pos += 1
                return obj
            if sep == 0x2C:
                self.pos += 1
                continue
            raise ResultSyntaxError("expected ',' or '}' in object")

    def _parse_array(self, depth: int) -> list[Any]:
        if depth > self.max_depth:
            raise ResultSyntaxError("JSON nesting depth exceeded")
        self.pos += 1  # consume '['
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
                raise ResultSyntaxError("unterminated array")
            sep = self.data[self.pos]
            if sep == 0x5D:
                self.pos += 1
                return arr
            if sep == 0x2C:
                self.pos += 1
                continue
            raise ResultSyntaxError("expected ',' or ']' in array")

    def parse(self) -> Any:
        if self.data[:3] == b"\xef\xbb\xbf":
            raise ResultSyntaxError("UTF-8 BOM is forbidden")
        self._skip_ws()
        if self.pos >= self.n:
            raise ResultSyntaxError("empty JSON input")
        value = self._parse_value(0)
        self._skip_ws()
        if self.pos != self.n:
            raise ResultSyntaxError("trailing content after JSON value")
        return value

    def hash_canonical(self, hasher: hashlib._Hash) -> int:
        """Strictly parse and stream canonical compact ASCII JSON into hasher.

        Returns canonical byte length. Only keeps the current element of arrays
        in memory so 50+ MiB results do not inflate Python RSS.
        """
        if self.data[:3] == b"\xef\xbb\xbf":
            raise ResultSyntaxError("UTF-8 BOM is forbidden")
        self._skip_ws()
        if self.pos >= self.n:
            raise ResultSyntaxError("empty JSON input")
        size = self._hash_value(0, hasher)
        self._skip_ws()
        if self.pos != self.n:
            raise ResultSyntaxError("trailing content after JSON value")
        return size

    def _skip_string_validate(self) -> str:
        return self._parse_string()

    def _skip_value_validate(self, depth: int) -> None:
        if self.pos >= self.n:
            raise ResultSyntaxError("unexpected end of JSON input")
        b = self.data[self.pos]
        if b == 0x7B:
            if depth + 1 > self.max_depth:
                raise ResultSyntaxError("JSON nesting depth exceeded")
            self.pos += 1
            self._skip_ws()
            if self.pos < self.n and self.data[self.pos] == 0x7D:
                self.pos += 1
                return
            seen: set[str] = set()
            while True:
                self._skip_ws()
                key = self._skip_string_validate()
                if key in seen:
                    raise ResultSyntaxError("duplicate decoded object key")
                seen.add(key)
                self._skip_ws()
                self._expect_byte(0x3A, "expected ':' after object key")
                self._skip_ws()
                self._skip_value_validate(depth + 1)
                self._skip_ws()
                if self.pos >= self.n:
                    raise ResultSyntaxError("unterminated object")
                sep = self.data[self.pos]
                if sep == 0x7D:
                    self.pos += 1
                    return
                if sep == 0x2C:
                    self.pos += 1
                    continue
                raise ResultSyntaxError("expected ',' or '}' in object")
        if b == 0x5B:
            if depth + 1 > self.max_depth:
                raise ResultSyntaxError("JSON nesting depth exceeded")
            self.pos += 1
            self._skip_ws()
            if self.pos < self.n and self.data[self.pos] == 0x5D:
                self.pos += 1
                return
            while True:
                self._skip_ws()
                self._skip_value_validate(depth + 1)
                self._skip_ws()
                if self.pos >= self.n:
                    raise ResultSyntaxError("unterminated array")
                sep = self.data[self.pos]
                if sep == 0x5D:
                    self.pos += 1
                    return
                if sep == 0x2C:
                    self.pos += 1
                    continue
                raise ResultSyntaxError("expected ',' or ']' in array")
        if b == 0x22:
            self._skip_string_validate()
            return
        if b == 0x74:
            if self.data[self.pos : self.pos + 4] == b"true":
                self.pos += 4
                return
            raise ResultSyntaxError("invalid literal")
        if b == 0x66:
            if self.data[self.pos : self.pos + 5] == b"false":
                self.pos += 5
                return
            raise ResultSyntaxError("invalid literal")
        if b == 0x6E:
            if self.data[self.pos : self.pos + 4] == b"null":
                self.pos += 4
                return
            raise ResultSyntaxError("invalid literal")
        if b == 0x2D or (0x30 <= b <= 0x39):
            self._parse_number_token()
            return
        raise ResultSyntaxError("unexpected token")

    def _hash_value(self, depth: int, hasher: hashlib._Hash, validate_only_spans: bool = True) -> int:
        if self.pos >= self.n:
            raise ResultSyntaxError("unexpected end of JSON input")
        b = self.data[self.pos]
        if b == 0x7B:
            if depth < 2 and validate_only_spans:
                # Two-pass only at depth 0/1 (root & reconciliation) so large
                # arrays (attempts, aggregates) stream one element at a time.
                if depth + 1 > self.max_depth:
                    raise ResultSyntaxError("JSON nesting depth exceeded")
                self.pos += 1
                self._skip_ws()
                spans: dict[str, int] = {}
                if self.pos < self.n and self.data[self.pos] == 0x7D:
                    self.pos += 1
                    hasher.update(b"{}")
                    return 2
                while True:
                    self._skip_ws()
                    key = self._parse_string()
                    if key in spans:
                        raise ResultSyntaxError("duplicate decoded object key")
                    self._skip_ws()
                    self._expect_byte(0x3A, "expected ':' after object key")
                    self._skip_ws()
                    spans[key] = self.pos
                    self._skip_value_validate(depth + 1)
                    self._skip_ws()
                    if self.pos >= self.n:
                        raise ResultSyntaxError("unterminated object")
                    sep = self.data[self.pos]
                    if sep == 0x7D:
                        self.pos += 1
                        end_pos = self.pos
                        break
                    if sep == 0x2C:
                        self.pos += 1
                        continue
                    raise ResultSyntaxError("expected ',' or '}' in object")
                hasher.update(b"{")
                total = 1
                for i, key in enumerate(sorted(spans.keys())):
                    if i > 0:
                        hasher.update(b",")
                        total += 1
                    kenc = json.dumps(key, ensure_ascii=True).encode("ascii") + b":"
                    hasher.update(kenc)
                    total += len(kenc)
                    self.pos = spans[key]
                    total += self._hash_value(depth + 1, hasher, validate_only_spans=True)
                hasher.update(b"}")
                self.pos = end_pos
                return total + 1
            obj = self._parse_object(depth + 1)
            encoded = canonical_bytes(obj)
            hasher.update(encoded)
            return len(encoded)
        if b == 0x5B:
            if depth + 1 > self.max_depth:
                raise ResultSyntaxError("JSON nesting depth exceeded")
            self.pos += 1
            self._skip_ws()
            hasher.update(b"[")
            total = 1
            if self.pos < self.n and self.data[self.pos] == 0x5D:
                self.pos += 1
                hasher.update(b"]")
                return total + 1
            first = True
            while True:
                if not first:
                    hasher.update(b",")
                    total += 1
                first = False
                self._skip_ws()
                total += self._hash_value(depth + 1, hasher, validate_only_spans=False)
                self._skip_ws()
                if self.pos >= self.n:
                    raise ResultSyntaxError("unterminated array")
                sep = self.data[self.pos]
                if sep == 0x5D:
                    self.pos += 1
                    hasher.update(b"]")
                    return total + 1
                if sep == 0x2C:
                    self.pos += 1
                    continue
                raise ResultSyntaxError("expected ',' or ']' in array")
        if b == 0x22:
            enc = json.dumps(self._parse_string(), ensure_ascii=True).encode("ascii")
            hasher.update(enc)
            return len(enc)
        if b == 0x74:
            if self.data[self.pos : self.pos + 4] == b"true":
                self.pos += 4
                hasher.update(b"true")
                return 4
            raise ResultSyntaxError("invalid literal")
        if b == 0x66:
            if self.data[self.pos : self.pos + 5] == b"false":
                self.pos += 5
                hasher.update(b"false")
                return 5
            raise ResultSyntaxError("invalid literal")
        if b == 0x6E:
            if self.data[self.pos : self.pos + 4] == b"null":
                self.pos += 4
                hasher.update(b"null")
                return 4
            raise ResultSyntaxError("invalid literal")
        if b == 0x2D or (0x30 <= b <= 0x39):
            tok = self._parse_number_token()
            hasher.update(tok)
            return len(tok)
        raise ResultSyntaxError("unexpected token")


def parse_strict_json(raw: bytes, max_depth: int = MAX_RESULT_DEPTH) -> Any:
    """Parse raw bytes strictly according to Brief §6.5."""
    return _StrictScanner(raw, max_depth=max_depth).parse()


def canonical_bytes(value: Any) -> bytes:
    """Serialize parsed JSON value in canonical form (Brief §10.2):
    sorted keys, compact separators, ASCII-escaped, no trailing LF.
    """
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def canonical_digest_strict(raw: bytes, max_depth: int = MAX_RESULT_DEPTH) -> tuple[str, int]:
    """Validate raw JSON strictly and return (sha256_hex, canonical_byte_len)."""
    hasher = hashlib.sha256()
    scanner = _StrictScanner(raw, max_depth=max_depth)
    size = scanner.hash_canonical(hasher)
    return hasher.hexdigest(), size


def canonical_digest_strict_file(path: str, max_depth: int = MAX_RESULT_DEPTH) -> tuple[str, int]:
    """Strictly canonical-hash a JSON result file via mmap without copying into RAM."""
    import mmap
    import os

    st = os.stat(path)
    if st.st_size == 0:
        raise ResultSyntaxError("empty JSON input")
    with open(path, "rb") as f:
        with mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
            hasher = hashlib.sha256()
            scanner = _StrictScanner(mm, max_depth=max_depth)  # type: ignore[arg-type]
            size = scanner.hash_canonical(hasher)
            return hasher.hexdigest(), size


def strict_equal(actual: Any, expected: Any, path: str = "$") -> tuple[bool, str]:
    """Compare two parsed JSON values with exact type equality at every level."""
    # Mutant M04 anchor: strict type equality check
    if type(actual) is not type(expected):
        return False, f"type mismatch at {path}: got {type(actual).__name__}, expected {type(expected).__name__}"
    if isinstance(actual, dict):
        actual_keys = set(actual.keys())
        expected_keys = set(expected.keys())
        if actual_keys != expected_keys:
            missing = sorted(expected_keys - actual_keys)
            extra = sorted(actual_keys - expected_keys)
            return False, f"key mismatch at {path}: missing={missing} extra={extra}"
        for k in sorted(actual_keys):
            ok, msg = strict_equal(actual[k], expected[k], f"{path}.{k}")
            if not ok:
                return False, msg
        return True, ""
    if isinstance(actual, list):
        if len(actual) != len(expected):
            return False, f"length mismatch at {path}: got {len(actual)}, expected {len(expected)}"
        for i, (av, ev) in enumerate(zip(actual, expected)):
            ok, msg = strict_equal(av, ev, f"{path}[{i}]")
            if not ok:
                return False, msg
        return True, ""
    if actual != expected:
        return False, f"value mismatch at {path}: got {actual!r}, expected {expected!r}"
    return True, ""


def compare_result_bytes(actual_raw: bytes, expected_raw: bytes) -> tuple[str, str]:
    """Return ('accepted', '') or ('RESULT_SYNTAX'|'RESULT_MISMATCH', detail)."""
    try:
        actual = parse_strict_json(actual_raw)
    except ResultSyntaxError as exc:
        return "RESULT_SYNTAX", str(exc)
    expected = parse_strict_json(expected_raw)
    ok, msg = strict_equal(actual, expected)
    if not ok:
        return "RESULT_MISMATCH", msg
    return "accepted", ""


def compare_result_canonical(actual_raw: bytes, expected_sha256: str, expected_size: int) -> tuple[str, str]:
    """Validate stdout strictly and compare its canonical SHA-256 and byte length."""
    try:
        got_sha, got_size = canonical_digest_strict(actual_raw)
    except ResultSyntaxError as exc:
        return "RESULT_SYNTAX", str(exc)
    if got_sha != expected_sha256 or got_size != expected_size:
        return (
            "RESULT_MISMATCH",
            f"canonical mismatch: got ({got_sha}, {got_size}), expected ({expected_sha256}, {expected_size})",
        )
    return "accepted", ""


def compare_result_canonical_file(path: str, expected_sha256: str, expected_size: int) -> tuple[str, str]:
    """Validate a large stdout file strictly via mmap and compare canonical digest and size."""
    try:
        got_sha, got_size = canonical_digest_strict_file(path)
    except ResultSyntaxError as exc:
        return "RESULT_SYNTAX", str(exc)
    if got_sha != expected_sha256 or got_size != expected_size:
        return (
            "RESULT_MISMATCH",
            f"canonical mismatch: got ({got_sha}, {got_size}), expected ({expected_sha256}, {expected_size})",
        )
    return "accepted", ""
