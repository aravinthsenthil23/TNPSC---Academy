"""Strict TNPSC official-host allowlist and canonical URL normalization."""

from __future__ import annotations

from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse

OFFICIAL_HOST = "tnpsc.gov.in"
ALLOWED_SCHEMES = {"http", "https"}
TRACKING_PARAM_PREFIXES = ("utm_",)
TRACKING_PARAMS = {"fbclid", "gclid", "mc_cid", "mc_eid", "ref"}


def is_official_tnpsc_url(url: str) -> bool:
    """Allow only HTTP(S) URLs hosted on tnpsc.gov.in or its subdomains."""
    if not url:
        return False
    parsed = urlparse(url.strip())
    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        return False
    host = (parsed.hostname or "").lower().rstrip(".")
    return host == OFFICIAL_HOST or host.endswith(f".{OFFICIAL_HOST}")


def normalize_canonical_url(href: str, base_url: str | None = None) -> str | None:
    """Resolve relative links, strip fragments/tracking params, preserve ASP.NET ?key=.

    Returns None for non-HTTP(S) schemes or non-tnpsc.gov.in hosts.
    """
    raw = (href or "").strip()
    if not raw or raw.startswith(("#", "javascript:", "mailto:", "tel:", "data:")):
        return None
    resolved = urljoin(base_url, raw) if base_url else raw
    parsed = urlparse(resolved)
    scheme = parsed.scheme.lower()
    if scheme not in ALLOWED_SCHEMES:
        return None
    host = (parsed.hostname or "").lower().rstrip(".")
    if not (host == OFFICIAL_HOST or host.endswith(f".{OFFICIAL_HOST}")):
        return None

    # Rebuild netloc preserving explicit non-default port.
    netloc = host
    if parsed.port is not None:
        if (scheme == "http" and parsed.port != 80) or (scheme == "https" and parsed.port != 443):
            netloc = f"{host}:{parsed.port}"

    # Strip tracking query params while strictly preserving meaningful params like `key=`.
    kept_params: list[tuple[str, str]] = []
    for k, v in parse_qsl(parsed.query, keep_blank_values=True):
        kl = k.lower()
        if kl in TRACKING_PARAMS or kl.startswith(TRACKING_PARAM_PREFIXES):
            continue
        kept_params.append((k, v))
    query = urlencode(kept_params, doseq=True)

    # Collapse redundant whitespace in path and avoid stripping meaningful extensions.
    path = parsed.path or "/"
    return urlunparse((scheme, netloc, path, "", query, ""))


def is_pdf_url(url: str) -> bool:
    """Return True when the canonical URL path ends with .pdf."""
    return urlparse(url).path.lower().endswith(".pdf")


def is_tnpsc_detail_page(url: str) -> bool:
    """Return True when URL points to an internal TNPSC HTML/ASPX index or detail page."""
    if not is_official_tnpsc_url(url):
        return False
    path = urlparse(url).path.lower()
    if path.endswith(".pdf"):
        return False
    return path.endswith((".aspx", ".html", ".htm")) or (
        "tentativesubjects" in path or "answerkey" in path or "previous-question" in path
    )
