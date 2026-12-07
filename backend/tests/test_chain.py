import ssl
from datetime import datetime, timedelta, timezone

import certifi
import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from ingest.chain import build_context, issued_by_trusted_root, public_url


def test_context_trusts_only_the_certifi_bundle():
    """The Windows store holds expired certificates that break valid chains."""
    expected = ssl.create_default_context(cafile=certifi.where())
    context = build_context()
    assert sorted(context.get_ca_certs(binary_form=True)) == sorted(
        expected.get_ca_certs(binary_form=True)
    )
    assert context.verify_mode == ssl.CERT_REQUIRED
    assert context.check_hostname is True


@pytest.mark.filterwarnings(
    "ignore:Parsed a serial number:cryptography.utils.CryptographyDeprecationWarning"
)
def test_self_signed_certificate_is_not_a_trusted_issuer():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "untrusted.example")])
    now = datetime.now(timezone.utc)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(1)
        .not_valid_before(now)
        .not_valid_after(now + timedelta(days=1))
        .sign(key, hashes.SHA256())
    )
    assert issued_by_trusted_root(certificate) is False


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/ca.crt",
        "http://169.254.169.254/latest/meta-data",
        "http://10.0.0.5/ca.crt",
        "http://[::1]/ca.crt",
        "http://93.184.215.14:8080/ca.crt",
        "http://user@93.184.215.14/ca.crt",
        "file:///etc/passwd",
    ],
)
def test_certificate_url_must_be_public(url: str):
    assert public_url(url) is False


def test_public_certificate_url_is_accepted():
    assert public_url("http://93.184.215.14/ca.crt") is True
