import ipaddress
import socket
import ssl
import warnings
from pathlib import Path
from urllib.parse import urlsplit

import certifi
import httpx
from cryptography import x509
from cryptography.utils import CryptographyDeprecationWarning
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa
from cryptography.hazmat.primitives.serialization import Encoding
from cryptography.x509.oid import AuthorityInformationAccessOID, ExtensionOID

from ingest.fetch import TIMEOUT_SECONDS, BlockedURL, TooLarge, get_checked

MAX_CERTIFICATE_BYTES = 64 * 1024

_ROOTS: list[x509.Certificate] | None = None


def build_context() -> ssl.SSLContext:
    # Pin the roots to certifi: the Windows store can build a chain through an
    # expired certificate and reject sites whose certificates are valid.
    return ssl.create_default_context(cafile=certifi.where())


def open_client() -> httpx.Client:
    context = build_context()
    return httpx.Client(
        transport=ChainCompletingTransport(context),
        # get_checked follows redirects itself, one checked hop at a time.
        follow_redirects=False,
        timeout=TIMEOUT_SECONDS,
    )


class ChainCompletingTransport(httpx.HTTPTransport):
    def __init__(self, context: ssl.SSLContext) -> None:
        super().__init__(verify=context)
        self._context = context
        self._tried: set[str] = set()

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        try:
            return super().handle_request(request)
        except httpx.ConnectError as exc:
            host = request.url.host
            if host in self._tried or "unable to get local issuer certificate" not in str(exc):
                raise
            self._tried.add(host)
            if not install_missing_issuer(self._context, host):
                raise
            return super().handle_request(request)


def issued_by_trusted_root(certificate: x509.Certificate) -> bool:
    for root in _trusted_roots():
        if root.subject != certificate.issuer:
            continue
        try:
            _verify_signature(certificate, root)
        except Exception:
            continue
        return True
    return False


def install_missing_issuer(context: ssl.SSLContext, host: str) -> bool:
    leaf = _peer_leaf(host)
    if leaf is None:
        return False
    for uri in _issuer_uris(leaf):
        intermediate = _download_certificate(uri)
        if intermediate is None or not issued_by_trusted_root(intermediate):
            continue
        pem = intermediate.public_bytes(Encoding.PEM).decode("ascii")
        context.load_verify_locations(cadata=pem)
        return True
    return False


def _trusted_roots() -> list[x509.Certificate]:
    global _ROOTS
    if _ROOTS is None:
        pem = Path(certifi.where()).read_bytes()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", category=CryptographyDeprecationWarning)
            _ROOTS = list(x509.load_pem_x509_certificates(pem))
    return _ROOTS


def _verify_signature(child: x509.Certificate, issuer: x509.Certificate) -> None:
    public_key = issuer.public_key()
    algorithm = child.signature_hash_algorithm
    if algorithm is None:
        raise ValueError("unsupported signature")
    if isinstance(public_key, rsa.RSAPublicKey):
        public_key.verify(
            child.signature,
            child.tbs_certificate_bytes,
            padding.PKCS1v15(),
            algorithm,
        )
        return
    if isinstance(public_key, ec.EllipticCurvePublicKey):
        public_key.verify(
            child.signature,
            child.tbs_certificate_bytes,
            ec.ECDSA(algorithm),
        )
        return
    raise ValueError("unsupported key")


def _peer_leaf(host: str) -> x509.Certificate | None:
    context = ssl._create_unverified_context()
    try:
        with socket.create_connection((host, 443), timeout=TIMEOUT_SECONDS) as sock:
            with context.wrap_socket(sock, server_hostname=host) as tls:
                der = tls.getpeercert(binary_form=True)
    except OSError:
        return None
    if not der:
        return None
    return x509.load_der_x509_certificate(der)


def _issuer_uris(leaf: x509.Certificate) -> list[str]:
    try:
        access = leaf.extensions.get_extension_for_oid(
            ExtensionOID.AUTHORITY_INFORMATION_ACCESS
        ).value
    except x509.ExtensionNotFound:
        return []
    uris: list[str] = []
    for description in access:
        if description.access_method != AuthorityInformationAccessOID.CA_ISSUERS:
            continue
        location = description.access_location.value
        if isinstance(location, str) and location.startswith(("http://", "https://")):
            uris.append(location)
    return uris


def public_url(url: str) -> bool:
    """True for a plain web URL whose host resolves only to public addresses.

    The issuer URL comes from a certificate that is not verified yet, so it must
    not be able to point the crawler at the machine or network it runs in.
    """
    try:
        parsed = urlsplit(url)
        if parsed.scheme not in ("http", "https") or parsed.username or parsed.password:
            return False
        if parsed.port not in (None, 80, 443) or not parsed.hostname:
            return False
        found = socket.getaddrinfo(parsed.hostname, None, type=socket.SOCK_STREAM)
        addresses = [ipaddress.ip_address(entry[4][0]) for entry in found]
    except (OSError, ValueError):
        return False
    return bool(addresses) and all(
        address.is_global and not address.is_multicast for address in addresses
    )


def _download_certificate(uri: str) -> x509.Certificate | None:
    try:
        with httpx.Client() as client:
            response = get_checked(
                client, uri, allowed=public_url, max_bytes=MAX_CERTIFICATE_BYTES
            )
    except (httpx.HTTPError, httpx.InvalidURL, BlockedURL, TooLarge):
        return None
    if response.status != 200:
        return None
    payload = response.body
    try:
        if b"-----BEGIN" in payload:
            return x509.load_pem_x509_certificate(payload)
        return x509.load_der_x509_certificate(payload)
    except ValueError:
        return None
