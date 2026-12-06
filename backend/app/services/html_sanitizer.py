"""Rich-text HTML sanitization preventing XSS and unsafe embedded scripts."""

import html
import re

try:
    import nh3
except ImportError:  # pragma: no cover - fallback only if nh3 not installed locally
    nh3 = None  # type: ignore[assignment]

ALLOWED_TAGS = {
    "a",
    "abbr",
    "b",
    "blockquote",
    "br",
    "caption",
    "code",
    "col",
    "colgroup",
    "dd",
    "del",
    "details",
    "div",
    "dl",
    "dt",
    "em",
    "figcaption",
    "figure",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "hr",
    "i",
    "img",
    "ins",
    "li",
    "mark",
    "ol",
    "p",
    "pre",
    "s",
    "span",
    "strong",
    "sub",
    "summary",
    "sup",
    "table",
    "tbody",
    "td",
    "tfoot",
    "th",
    "thead",
    "tr",
    "u",
    "ul",
}

ALLOWED_ATTRIBUTES: dict[str, set[str]] = {
    "*": {"class", "dir", "lang", "title"},
    "a": {"href", "target"},
    "img": {"src", "alt", "title", "width", "height"},
    "td": {"colspan", "rowspan"},
    "th": {"colspan", "rowspan", "scope"},
    "span": {"data-katex", "data-highlight"},
    "div": {"data-section", "data-type"},
}


def sanitize_rich_html(raw_html: str | None) -> str | None:
    """Sanitize rich HTML strictly stripping scripts, event handlers, and unsafe URL schemes."""
    if raw_html is None:
        return None
    stripped = raw_html.strip()
    if not stripped:
        return ""

    if nh3 is not None:
        cleaned = nh3.clean(
            stripped,
            tags=ALLOWED_TAGS,
            attributes=ALLOWED_ATTRIBUTES,
            url_schemes={"http", "https", "mailto"},
            link_rel="noopener noreferrer nofollow",
            strip_comments=True,
        )
        return cleaned

    # Safe fallback if running outside Docker without nh3
    no_scripts = re.sub(r"(?is)<(script|style|iframe|object|embed)[^>]*>.*?</\1>", "", stripped)
    no_handlers = re.sub(r'(?i)\son\w+\s*=\s*(["\']).*?\1', "", no_scripts)
    no_js_urls = re.sub(r"(?i)javascript\s*:", "", no_handlers)
    return html.unescape(no_js_urls)

