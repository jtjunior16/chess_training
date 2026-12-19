"""HTTPS downloads for the data scripts (puzzles, openings, Stockfish, games).

Python's default certificate check uses the operating system's store as OpenSSL sees it, which
can lag behind new certificate chains: in December 2026 it rejected database.lichess.org's new
Let's Encrypt chain (intermediate YE2) as "certificate has expired", while the certificate
itself was valid. `open_url` verifies against certifi's current CA bundle instead. Verification
stays on; to fix a future failure, update certifi (`uv lock --upgrade-package certifi`).
"""

from __future__ import annotations

import ssl
import urllib.request
from functools import cache
from http.client import HTTPResponse

import certifi


@cache
def https_context() -> ssl.SSLContext:
    """A verifying TLS context backed by certifi's CA bundle."""
    return ssl.create_default_context(cafile=certifi.where())


def open_url(url: str, timeout: float = 60) -> HTTPResponse:
    """Open an https URL with certificate and hostname checks on."""
    if not url.startswith("https://"):
        raise ValueError(f"Only https downloads are allowed: {url}")
    return urllib.request.urlopen(url, context=https_context(), timeout=timeout)  # noqa: S310
