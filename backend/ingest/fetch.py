import re
from collections.abc import Callable
from typing import NamedTuple
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx
from pydantic import BaseModel

ALLOWED_HOST_SUFFIXES: tuple[str, ...] = (
    "interno.gov.it",
    "poliziadistato.it",
    "portaleimmigrazione.it",
    "integrazionemigranti.gov.it",
    "normattiva.it",
    "gazzettaufficiale.it",
    "spid.gov.it",
    "agenziaentrate.gov.it",
    "inps.it",
    "inail.it",
    "salute.gov.it",
    "sanita.finanze.it",
    "regione.lombardia.it",
    "lavoro.gov.it",
    "giustizia.it",
    "registroimprese.it",
    "mur.gov.it",
    "cimea.it",
    "ilportaledellautomobilista.it",
    "anagrafenazionale.interno.it",
    "dlci.interno.it",
    "mit.gov.it",
    "universitaly.it",
    "unica.istruzione.gov.it",
)

USER_AGENT = "PracticaMIA-bot/0.1 (public administration study assistant)"
TIMEOUT_SECONDS = 20
MAX_REDIRECTS = 3
MAX_BODY_BYTES = 20 * 1024 * 1024
FORBIDDEN_URL_SUBSTRING = "0554_initaliainregola"
# a whole path segment: "/accedi-allo-spid" is a public page that explains how to sign in
_SIGN_IN_PATH = re.compile(r"(?:^|/)(?:login|accedi)(?:[/.]|$)")


class FetchResult(BaseModel):
    url: str
    status: int
    content_type: str
    body: bytes
    skipped_reason: str | None
    # where the redirects ended, which is what relative links on the page are relative to
    final_url: str = ""


class BlockedURL(Exception):
    """A URL, or a redirect target, failed the check and was not requested."""


class TooLarge(Exception):
    """The response body went over the size limit."""


class Download(NamedTuple):
    url: str
    status: int
    content_type: str
    body: bytes


def get_checked(
    client: httpx.Client,
    url: str,
    *,
    allowed: Callable[[str], bool],
    max_bytes: int = MAX_BODY_BYTES,
    headers: dict[str, str] | None = None,
) -> Download:
    """GET that checks every hop before requesting it and caps the decoded body."""
    request = client.build_request("GET", url, headers=headers, timeout=TIMEOUT_SECONDS)
    for _ in range(MAX_REDIRECTS + 1):
        if not allowed(str(request.url)):
            raise BlockedURL(str(request.url))
        response = client.send(request, stream=True, follow_redirects=False)
        try:
            if response.next_request is not None:
                request = response.next_request
                continue
            body = bytearray()
            for piece in response.iter_bytes(65536):
                body += piece
                if len(body) > max_bytes:
                    raise TooLarge(str(request.url))
            return Download(
                url=str(request.url),
                status=response.status_code,
                content_type=response.headers.get("content-type", ""),
                body=bytes(body),
            )
        finally:
            response.close()
    raise httpx.TooManyRedirects("too many redirects", request=request)


def robots_parser(status_code: int, body: str) -> RobotFileParser | None:
    """A 4xx robots.txt is unavailable (RFC 9309), so the site has no rules.

    A 5xx response or any other status means the file could not be read.
    """
    if 400 <= status_code <= 499:
        parser = RobotFileParser()
        parser.allow_all = True
        return parser
    if status_code != 200:
        return None
    parser = RobotFileParser()
    parser.parse(body.splitlines())
    return parser


def host_allowed(url: str) -> bool:
    if FORBIDDEN_URL_SUBSTRING in url:
        return False
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return False
    host = (parsed.hostname or "").casefold()
    for suffix in ALLOWED_HOST_SUFFIXES:
        s = suffix.casefold()
        if host == s or host.endswith("." + s):
            return True
    return False


def _skip(url: str, reason: str) -> FetchResult:
    return FetchResult(
        url=url,
        status=0,
        content_type="",
        body=b"",
        skipped_reason=reason,
    )


def fetch_url(
    url: str,
    client: httpx.Client,
    robots_for: Callable[..., object | None],
    now: Callable[[], float],
    host_next: dict[str, float],
    sleep: Callable[[float], None],
) -> FetchResult:
    if not host_allowed(url):
        return _skip(url, "host")

    host = (urlparse(url).hostname or "").casefold()
    parser = robots_for(host)
    if parser is None:
        return _skip(url, "robots")
    if not parser.can_fetch(USER_AGENT, url):
        return _skip(url, "robots")

    current = now()
    wait_until = host_next.get(host, 0.0)
    if current < wait_until:
        sleep(wait_until - current)
        current = now()

    try:
        response = get_checked(
            client,
            url,
            allowed=host_allowed,
            headers={"User-Agent": USER_AGENT},
        )
    except BlockedURL:
        return _skip(url, "host")
    except TooLarge:
        return _skip(url, "size")
    finally:
        host_next[host] = current + 1.0

    media = _media_type(response.content_type)
    final_path = urlparse(response.url).path.casefold()
    if _SIGN_IN_PATH.search(final_path):
        reason = "login"
    elif media.casefold() not in ("text/html", "application/pdf"):
        reason = "type"
    else:
        reason = None

    return FetchResult(
        url=url,
        status=response.status,
        content_type=media,
        body=b"" if reason else response.body,
        skipped_reason=reason,
        final_url=response.url,
    )


def _media_type(content_type: str) -> str:
    return content_type.split(";", 1)[0].strip()