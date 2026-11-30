"""Polite async HTTP: global + per-host concurrency, timeouts, retries, robots.txt, crawl-delay."""
from __future__ import annotations

import asyncio
import logging
import random
import time
from collections import defaultdict
from urllib.parse import urlsplit

import httpx

from .config import Settings
from .robots import Robots, parse_robots

log = logging.getLogger("7am.net")

ACCEPT = "text/html,application/xhtml+xml,application/xml;q=0.9,application/rss+xml,application/atom+xml;q=0.9,*/*;q=0.8"


class FetchError(Exception):
    def __init__(self, url: str, reason: str):
        super().__init__(f"{reason}: {url}")
        self.url = url
        self.reason = reason


class Http:
    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None):
        self.s = settings
        self.client = httpx.AsyncClient(
            timeout=httpx.Timeout(settings.http_timeout, connect=min(10.0, settings.http_timeout)),
            follow_redirects=True,
            max_redirects=8,
            headers={
                "User-Agent": settings.user_agent,
                "Accept": ACCEPT,
                "Accept-Language": "en-IN,en;q=0.9,hi;q=0.8,mr;q=0.8",
            },
            limits=httpx.Limits(max_connections=settings.concurrency * 2,
                                max_keepalive_connections=settings.concurrency),
            transport=transport,
        )
        self.sem = asyncio.Semaphore(settings.concurrency)
        self.host_sems: dict[str, asyncio.Semaphore] = defaultdict(
            lambda: asyncio.Semaphore(settings.per_host_concurrency))
        self.host_last: dict[str, float] = {}
        self.robots: dict[str, Robots] = {}
        self.robots_locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        self.host_failures: dict[str, int] = defaultdict(int)  # consecutive 403/5xx/timeouts
        self.requests = 0
        self.not_modified = 0
        # ETag / Last-Modified per URL, for polite "only if changed" polling of feeds and sitemaps
        self.validators: dict[str, dict] = {}

    MAX_HOST_FAILURES = 5

    def _host_down(self, host: str) -> bool:
        return self.host_failures[host] >= self.MAX_HOST_FAILURES

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        await self.client.aclose()

    # ------------------------------------------------------------------ robots.txt
    async def get_robots(self, url: str) -> Robots:
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        if origin in self.robots:
            return self.robots[origin]
        async with self.robots_locks[origin]:
            if origin in self.robots:
                return self.robots[origin]
            robots = await self._fetch_robots(origin)
            self.robots[origin] = robots
            return robots

    async def _fetch_robots(self, origin: str) -> Robots:
        reason = "error"
        for attempt in range(2):
            try:
                async with self.sem:
                    self.requests += 1
                    r = await self.client.get(origin + "/robots.txt", timeout=10.0)
                if r.status_code == 200:
                    ctype = r.headers.get("content-type", "")
                    if "html" in ctype and "<html" in r.text[:500].lower():
                        return Robots()  # soft-404 page → no rules
                    return parse_robots(r.text, self.s.robots_token)
                if 400 <= r.status_code < 500:
                    return Robots()  # RFC 9309: unavailable → allowed
                reason = f"HTTP {r.status_code}"  # 5xx: retry once, then assume complete disallow
            except httpx.ConnectError as e:
                msg = str(e).lower()
                reason = "TLS certificate error" if "certificate" in msg or "ssl" in msg else "connection failed / DNS"
                break
            except httpx.HTTPError as e:
                reason = type(e).__name__
            await asyncio.sleep(1.0 + attempt)
        return Robots(disallow_all=True, reason=reason)

    async def allowed(self, url: str) -> bool:
        return (await self.get_robots(url)).can_fetch(url)

    # ------------------------------------------------------------------ GET
    async def _get_head(self, url: str, headers: dict, timeout: float) -> httpx.Response:
        """Stream a page and stop after </head>: enough for title/og tags at a fraction of the bytes."""
        async with self.client.stream("GET", url, headers=headers, timeout=timeout) as r:
            keep = {k: v for k, v in r.headers.items() if k.lower() not in ("content-encoding", "content-length")}
            if r.status_code != 200:
                return httpx.Response(r.status_code, headers=keep, request=r.request)
            buf = bytearray()
            async for chunk in r.aiter_bytes():
                buf += chunk
                if b"</head>" in buf[-(len(chunk) + 8):] or len(buf) >= 160_000:
                    break
            return httpx.Response(200, headers=keep, content=bytes(buf), request=r.request)

    async def get(self, url: str, *, check_robots: bool = True, timeout: float | None = None,
                  max_bytes: int = 8_000_000, conditional: bool = False, head_only: bool = False) -> httpx.Response:
        """GET with robots.txt, politeness and retries.

        conditional=True sends If-None-Match / If-Modified-Since from the last fetch and may return a
        304 response (nothing new). head_only=True reads the page only up to </head>.
        """
        host = urlsplit(url).netloc.lower()
        headers: dict[str, str] = {}
        if conditional and url in self.validators:
            v = self.validators[url]
            if v.get("etag"):
                headers["If-None-Match"] = v["etag"]
            if v.get("lm"):
                headers["If-Modified-Since"] = v["lm"]
        if self._host_down(host):
            raise FetchError(url, "skipped: host kept failing (403/5xx/timeout)")
        if check_robots:
            robots = await self.get_robots(url)
            if robots.disallow_all:
                raise FetchError(url, f"site unreachable ({robots.reason})")
            if not robots.can_fetch(url):
                raise FetchError(url, "blocked by robots.txt")
            delay = min(robots.crawl_delay or 0.0, 10.0)
        else:
            delay = 0.0

        last_reason = "error"
        for attempt in range(self.s.http_retries + 1):
            try:
                async with self.host_sems[host]:
                    if delay:
                        wait = self.host_last.get(host, 0) + delay - time.monotonic()
                        if wait > 0:
                            await asyncio.sleep(wait)
                    async with self.sem:
                        self.requests += 1
                        self.host_last[host] = time.monotonic()
                        t = timeout or self.s.http_timeout
                        if head_only:
                            r = await self._get_head(url, headers, t)
                        else:
                            r = await self.client.get(url, headers=headers, timeout=t)
                if r.status_code == 304 and headers:
                    self.host_failures[host] = 0
                    self.not_modified += 1
                    return r
                if r.status_code == 200:
                    self.host_failures[host] = 0
                    if len(r.content) > max_bytes:
                        raise FetchError(url, "response too large")
                    if conditional:
                        etag, lm = r.headers.get("etag"), r.headers.get("last-modified")
                        if etag or lm:
                            self.validators[url] = {"etag": etag, "lm": lm, "ts": int(time.time())}
                    return r
                last_reason = f"HTTP {r.status_code}"
                if r.status_code in (429,) or r.status_code >= 500:
                    if r.status_code >= 500:
                        self.host_failures[host] += 1
                        if self._host_down(host):
                            break
                    retry_after = r.headers.get("retry-after", "")
                    wait = float(retry_after) if retry_after.isdigit() else 1.5 * (attempt + 1)
                    await asyncio.sleep(min(wait, 10) + random.random())
                    continue
                if r.status_code in (401, 403):
                    self.host_failures[host] += 1  # bot wall: stop hammering this host
                else:
                    self.host_failures[host] = 0  # a normal 404 etc. means the host answers us
                raise FetchError(url, last_reason)  # 4xx: don't retry
            except httpx.TimeoutException:
                last_reason = "timeout"
                self.host_failures[host] += 1
            except httpx.TooManyRedirects:
                raise FetchError(url, "too many redirects")
            except httpx.HTTPError as e:
                last_reason = type(e).__name__
                self.host_failures[host] += 1
            if self._host_down(host):
                break
            await asyncio.sleep(1.0 * (attempt + 1) + random.random() * 0.5)
        raise FetchError(url, last_reason)
