"""Small security helpers shared across the backend.

SSRF note: Myrtia's legitimate targets include local (127.0.0.1) and self-hosted
LAN/private endpoints (Ollama, vLLM), so we deliberately do NOT block loopback or
RFC1918 ranges. We only block cloud link-local metadata (169.254.0.0/16 and the
common metadata hostnames), which is never a legitimate model endpoint and is the
highest-value SSRF target (instance credentials).
"""

from __future__ import annotations

import ipaddress
import socket
from typing import Any
from urllib.parse import urlparse

from urllib3.exceptions import LocationParseError
from urllib3.util import parse_url

_METADATA_HOSTS = {
    "metadata.google.internal", "metadata", "metadata.goog",
}
# Metadata services that live outside the link-local range (AWS over IPv6, Alibaba).
_METADATA_IPS = {ipaddress.ip_address("fd00:ec2::254"), ipaddress.ip_address("100.100.100.200")}
_DEFAULT_PORTS = {"http": 80, "https": 443}


def _split_host(url: str) -> tuple[str, str, int | None] | None:
    """(scheme, host, port) of a URL, or None when it is malformed or ambiguous.

    Python's URL parser and the one `requests` connects with (urllib3) disagree on some
    malformed URLs: for `http://a\\@b/` the first says b and the second connects to a. A
    guard that reads one while the client uses the other can be bypassed, so a URL they
    disagree on is refused."""
    if any(c <= " " or c in "\\\x7f" for c in url):
        return None
    try:
        p, q = urlparse(url), parse_url(url)
        port = p.port
    except (ValueError, LocationParseError):
        return None
    host = (p.hostname or "").lower()
    if host != (q.host or "").strip("[]").lower() or port != q.port:
        return None
    return (p.scheme or "").lower(), host, port


def url_origin(url: Any) -> tuple[str, str, int] | None:
    """The server a URL points at, as (scheme, host, port); None when it has none."""
    parts = _split_host(str(url or ""))
    if not parts or parts[0] not in _DEFAULT_PORTS or not parts[1]:
        return None
    scheme, host, port = parts
    return scheme, host, port or _DEFAULT_PORTS[scheme]


def clean_api_key(key: Any) -> str | None:
    """The key without the whitespace a paste brings along. A key that cannot be sent as
    a header is refused here, because the HTTP client's own error would repeat it."""
    key = str(key or "").strip()
    if any(not "!" <= c <= "~" for c in key):
        raise ValueError("the API key contains spaces, line breaks or non-ASCII characters")
    return key or None


def without_key(text: Any, key: Any) -> str:
    """`text` with every occurrence of `key` masked, for messages that get shown or stored."""
    text, key = str(text), str(key or "").strip()
    return text.replace(key, "***redacted***") if key else text


def url_block_reason(url: str) -> str | None:
    """Return a reason string if the URL must be blocked, else None."""
    parts = _split_host(str(url))
    if parts is None:
        return "invalid url"
    scheme, host, _port = parts
    if scheme not in ("http", "https"):
        return f"scheme {scheme or '(none)'} not allowed (use http/https)"
    if not host:
        return "missing host"
    if host in _METADATA_HOSTS:
        return "cloud metadata host blocked"
    # Resolve and reject any address in the link-local range (metadata services).
    try:
        infos = socket.getaddrinfo(host, None)
    except Exception:  # noqa: BLE001 - let the request itself fail later
        return None
    for info in infos:
        addr = info[4][0]
        try:
            ip = ipaddress.ip_address(addr.split("%")[0])
        except ValueError:
            continue
        ip = getattr(ip, "ipv4_mapped", None) or ip
        if ip in _METADATA_IPS or ip.is_link_local:  # 169.254.0.0/16 / fe80::/10 — cloud metadata
            return "link-local / metadata address blocked"
    return None
