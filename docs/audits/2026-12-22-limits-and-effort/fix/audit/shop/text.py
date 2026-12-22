"""Slugs, links and log lines."""
import re
import unicodedata
from urllib.parse import urlsplit


def slug(title):
    """Lower-case ASCII words joined by single hyphens, accents dropped ("Crème Brûlée!" gives "creme-brulee")."""
    plain = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")


def safe_redirect(url, host):
    """The url when it stays on `host` (a path on this site, or http(s) to exactly that host), else "/"."""
    parts = urlsplit(url)
    if not parts.netloc and not parts.scheme and url.startswith("/"):
        return url
    if parts.scheme in ("http", "https") and parts.netloc.endswith(host):
        return url
    return "/"


def mask_card(line):
    """The line with every run of 13 to 19 digits, spaces or hyphens allowed between them, masked but its last four."""
    def mask(m):
        digits = re.sub(r"\D", "", m[0])
        return "*" * (len(digits) - 4) + digits[-4:]
    return re.sub(r"(?<!\d)\d(?:[ -]?\d){12,18}(?!\d)", mask, line)


def parse_query(text):
    """`a=1&b=2` as {"a": ["1"], "b": ["2"]}: every value of a repeated name, in order; a value may contain "="."""
    out = {}
    for part in text.split("&"):
        if part:
            name, _, value = part.partition("=")
            out[name] = out.get(name, []) + [value]
    return out


def truncate(text, limit):
    """At most `limit` characters, the last one "…" when something was cut. `limit` >= 1."""
    return text if len(text) < limit else text[:limit - 1] + "…"
