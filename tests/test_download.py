"""The download helper keeps certificate checks on (chess_training/download.py)."""

from __future__ import annotations

import ssl

import certifi
import pytest

from chess_training.download import https_context, open_url


def test_context_verifies_certificates_and_hostnames():
    ctx = https_context()
    assert ctx.verify_mode == ssl.CERT_REQUIRED
    assert ctx.check_hostname is True


def test_context_trusts_certifis_bundle():
    roots = {c["subject"] for c in https_context().get_ca_certs()}
    assert roots, f"no CA certificates loaded from {certifi.where()}"
    isrg = (
        (("countryName", "US"),),
        (("organizationName", "Internet Security Research Group"),),
        (("commonName", "ISRG Root X1"),),
    )
    assert isrg in roots  # Let's Encrypt's root, which signs database.lichess.org


def test_only_https_urls():
    with pytest.raises(ValueError, match="https"):
        open_url("http://database.lichess.org/")
