"""SSRF protection, domain allowlisting, and safe URL validation for document discovery/import."""

import ipaddress
import socket
from urllib.parse import urlparse

from app.core.exceptions import AppException


_NAT64_PREFIX = ipaddress.IPv6Network("64:ff9b::/96")


def is_ip_public(ip_str: str) -> bool:
    """Return True only if IP is globally routable (not private, loopback, link-local, or reserved)."""
    try:
        ip_obj = ipaddress.ip_address(ip_str.split("%", 1)[0])
    except ValueError:
        return False

    if isinstance(ip_obj, ipaddress.IPv6Address):
        if ip_obj.ipv4_mapped is not None:
            return is_ip_public(str(ip_obj.ipv4_mapped))
        if ip_obj in _NAT64_PREFIX:
            embedded_v4 = ipaddress.IPv4Address(int(ip_obj) & 0xFFFFFFFF)
            return is_ip_public(str(embedded_v4))

    return not (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def validate_safe_external_url(
    raw_url: str,
    *,
    allowed_domains: set[str] | None = None,
    resolve_dns: bool = True,
) -> str:
    """Validate URL scheme, allowlisted domain, and resolved IP addresses to prevent SSRF."""
    url = raw_url.strip()
    parsed = urlparse(url)
    if parsed.scheme not in ("https", "http"):
        raise AppException(
            "Only HTTPS/HTTP external URLs are permitted.",
            status_code=422,
            error_code="UNSAFE_URL_SCHEME",
        )
    hostname = (parsed.hostname or "").lower().strip(".")
    if not hostname:
        raise AppException("URL hostname is missing.", status_code=422, error_code="INVALID_URL")

    if hostname in {"localhost", "127.0.0.1", "0.0.0.0", "::1", "169.254.169.254"}:
        raise AppException(
            "Access to local or metadata hosts is forbidden.",
            status_code=422,
            error_code="SSRF_BLOCKED",
        )

    # Check if hostname is a literal private IP
    try:
        ipaddress.ip_address(hostname)
        if not is_ip_public(hostname):
            raise AppException(
                "Private or reserved IP targets are forbidden.",
                status_code=422,
                error_code="SSRF_BLOCKED",
            )
    except ValueError:
        pass

    if allowed_domains is not None:
        normalized_allowed = {d.lower().strip(".") for d in allowed_domains if d.strip()}
        domain_ok = any(
            hostname == dom or hostname.endswith(f".{dom}") for dom in normalized_allowed
        )
        if not domain_ok:
            raise AppException(
                f"Domain '{hostname}' is not in the approved knowledge source allowlist.",
                status_code=422,
                error_code="DOMAIN_NOT_ALLOWLISTED",
            )

    if resolve_dns:
        try:
            infos = socket.getaddrinfo(hostname, None)
            for info in infos:
                resolved_ip = str(info[4][0])
                if not is_ip_public(resolved_ip):
                    raise AppException(
                        "Destination resolved to a non-public IP address.",
                        status_code=422,
                        error_code="SSRF_BLOCKED",
                    )
        except AppException:
            raise
        except socket.gaierror as exc:
            raise AppException(
                f"Unable to resolve external domain '{hostname}'.",
                status_code=422,
                error_code="DNS_RESOLUTION_FAILED",
            ) from exc

    return url
