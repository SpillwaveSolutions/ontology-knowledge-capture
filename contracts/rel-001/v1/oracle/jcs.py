"""RFC 8785 JSON Canonicalization Scheme, restricted to the value types the
REL-001 contract uses: objects, arrays, strings, integers, booleans and null.

This oracle copy is independent of the implementation under src/. Floats are
refused so that number formatting can never make a digest ambiguous.
"""
from __future__ import annotations

import hashlib
from typing import Any

_ESC = {'"': '\\"', "\\": "\\\\", "\b": "\\b", "\f": "\\f", "\n": "\\n", "\r": "\\r", "\t": "\\t"}


def _string(s: str) -> str:
    out = ['"']
    for ch in s:
        if ch in _ESC:
            out.append(_ESC[ch])
        elif ord(ch) < 0x20:
            out.append("\\u%04x" % ord(ch))
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def _utf16_key(k: str) -> list[int]:
    return list(k.encode("utf-16-be"))


def canonicalize(value: Any) -> str:
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, int):
        if abs(value) > 2**53 - 1:
            raise ValueError("integer outside the IEEE 754 safe range")
        return str(value)
    if isinstance(value, float):
        raise ValueError("floats are not allowed in REL-001 canonical JSON")
    if isinstance(value, str):
        return _string(value)
    if isinstance(value, (list, tuple)):
        return "[" + ",".join(canonicalize(v) for v in value) + "]"
    if isinstance(value, dict):
        for k in value:
            if not isinstance(k, str):
                raise ValueError("object keys must be strings")
        items = sorted(value.items(), key=lambda kv: _utf16_key(kv[0]))
        return "{" + ",".join(_string(k) + ":" + canonicalize(v) for k, v in items) + "}"
    raise ValueError(f"unsupported type {type(value).__name__}")


def digest(value: Any) -> str:
    return hashlib.sha256(canonicalize(value).encode("utf-8")).hexdigest()
