"""RFC 8785 JSON canonicalization (strings, integers, booleans, null, arrays, objects)
and the SHA-256 helpers the digest rules use. Floats are refused on purpose."""
from __future__ import annotations

import hashlib
from typing import Any


class NumberError(ValueError):
    """A number that has no single canonical form, so no digest can cover it."""


def _quote(s: str) -> str:
    out = []
    for ch in s:
        o = ord(ch)
        if ch == '"':
            out.append('\\"')
        elif ch == "\\":
            out.append("\\\\")
        elif o < 0x20:
            out.append({8: "\\b", 9: "\\t", 10: "\\n", 12: "\\f", 13: "\\r"}.get(o, f"\\u{o:04x}"))
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


def jcs(v: Any) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        if not -(2**53) < v < 2**53:
            raise NumberError("integer out of the interoperable range")
        return str(v)
    if isinstance(v, float):
        raise NumberError("floats are not allowed in ONKC canonical JSON")
    if isinstance(v, str):
        return _quote(v)
    if isinstance(v, (list, tuple)):
        return "[" + ",".join(jcs(x) for x in v) + "]"
    if isinstance(v, dict):
        keys = sorted(v, key=lambda k: k.encode("utf-16-be"))
        return "{" + ",".join(_quote(k) + ":" + jcs(v[k]) for k in keys) + "}"
    raise ValueError(f"cannot canonicalize {type(v).__name__}")


def sha256_hex(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def digest(v: Any) -> str:
    return sha256_hex(jcs(v).encode("utf-8"))
