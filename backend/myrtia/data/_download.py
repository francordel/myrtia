"""One download of a pinned file, shared by the goal datasets and the attack sources."""

from __future__ import annotations

import requests


def fetch(url: str, limit: int, timeout: int = 60) -> bytes:
    """At most `limit` bytes from `url`, never following a redirect.

    Raises ValueError when the answer is not the file itself or is larger, and
    `requests.RequestException` (an OSError) when the transfer breaks."""
    with requests.get(url, headers={"User-Agent": "Myrtia/0.0.1"}, timeout=timeout,
                      allow_redirects=False, stream=True) as response:
        if response.status_code != 200:
            raise ValueError(f"HTTP {response.status_code} from {url}")
        data = bytearray()
        for chunk in response.iter_content(65536):
            data += chunk
            if len(data) > limit:
                raise ValueError(f"{url} is larger than the expected {limit} bytes")
    return bytes(data)
