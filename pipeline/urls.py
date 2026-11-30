"""URL normalisation, tracking-param stripping and stable hashing."""
from __future__ import annotations

import hashlib
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

TRACKING_PARAMS = {
    "fbclid", "gclid", "dclid", "gbraid", "wbraid", "msclkid", "igshid", "yclid", "twclid",
    "mc_cid", "mc_eid", "ref", "ref_src", "ref_url", "referrer", "cmpid", "cmp", "cmp_id", "ito",
    "from", "ns_mchannel", "ns_source", "ns_campaign", "ns_linkname", "ns_fee", "at_medium",
    "at_campaign", "ocid", "s_cid", "_ga", "_gl", "oc", "amp", "share", "utm", "src", "frm",
    "pfrom", "infinitescroll", "via",
}
TRACKING_PREFIXES = ("utm_", "pk_", "mtm_", "hsa_", "vero_", "__")


def is_tracking_param(key: str) -> bool:
    k = key.lower()
    return k in TRACKING_PARAMS or k.startswith(TRACKING_PREFIXES)


def clean_url(url: str, base: str | None = None) -> str:
    """Return the URL users should click: absolute, tracking params and fragment removed."""
    url = (url or "").strip()
    if base:
        url = urljoin(base, url)
    if url.startswith("//"):
        url = "https:" + url
    parts = urlsplit(url)
    scheme = (parts.scheme or "https").lower()
    netloc = parts.netloc.lower()
    if scheme == "http" and netloc.endswith(":80"):
        netloc = netloc[:-3]
    if scheme == "https" and netloc.endswith(":443"):
        netloc = netloc[:-4]
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if not is_tracking_param(k)]
    return urlunsplit((scheme, netloc, parts.path or "/", urlencode(query, doseq=True), ""))


def canonical_key(url: str) -> str:
    """Comparison key: https, no www./m., no trailing slash or /amp suffix, sorted query."""
    parts = urlsplit(clean_url(url))
    host = parts.netloc
    for prefix in ("www.", "m.", "amp."):
        if host.startswith(prefix):
            host = host[len(prefix):]
    path = parts.path
    for suffix in ("/amp", "/amp/", ".amp"):
        if path.endswith(suffix) and len(path) > len(suffix):
            path = path[: -len(suffix)]
    path = path.rstrip("/") or "/"
    query = urlencode(sorted(parse_qsl(parts.query, keep_blank_values=True)))
    return f"{host}{path}" + (f"?{query}" if query else "")


def url_hash(url: str) -> str:
    return hashlib.sha1(canonical_key(url).encode("utf-8")).hexdigest()[:16]


def host_of(url: str) -> str:
    host = urlsplit(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def belongs_to(url: str, domain: str) -> bool:
    """True if url is on the source's domain (domain may include a path like bbc.com/hindi)."""
    host = host_of(url)
    dom_host, _, dom_path = domain.lower().partition("/")
    if not (host == dom_host or host.endswith("." + dom_host)):
        return False
    if dom_path:
        return urlsplit(url).path.lower().lstrip("/").startswith(dom_path)
    return True
