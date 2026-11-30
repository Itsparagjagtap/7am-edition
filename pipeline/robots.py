"""Minimal RFC 9309 robots.txt parser (longest-match wins, Allow wins ties, * and $ wildcards).

Python's urllib.robotparser uses first-match semantics, which wrongly blocks sites that list
`Disallow: /` before more specific `Allow:` lines.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import unquote, urlsplit


@dataclass
class Rule:
    allow: bool
    pattern: str
    regex: re.Pattern

    @property
    def specificity(self) -> int:
        return len(self.pattern)


@dataclass
class Robots:
    rules: list[Rule] = field(default_factory=list)
    sitemaps: list[str] = field(default_factory=list)
    crawl_delay: float | None = None
    disallow_all: bool = False  # e.g. robots.txt unreachable (5xx) → RFC says assume full disallow
    reason: str = ""  # why disallow_all was set

    def can_fetch(self, url: str) -> bool:
        if self.disallow_all:
            return False
        parts = urlsplit(url)
        path = unquote(parts.path or "/") + (f"?{parts.query}" if parts.query else "")
        if path == "/robots.txt":
            return True
        best: Rule | None = None
        for rule in self.rules:
            if rule.regex.match(path):
                if (
                    best is None
                    or rule.specificity > best.specificity
                    or (rule.specificity == best.specificity and rule.allow and not best.allow)
                ):
                    best = rule
        return True if best is None else best.allow


def _compile(pattern: str) -> re.Pattern:
    anchored = pattern.endswith("$")
    body = pattern[:-1] if anchored else pattern
    regex = "".join(".*" if ch == "*" else re.escape(ch) for ch in unquote(body))
    return re.compile(regex + ("$" if anchored else ""))


def parse_robots(text: str, token: str) -> Robots:
    """Select the group matching `token` (case-insensitive), else the `*` group."""
    token = token.lower()
    groups: list[tuple[list[str], list[tuple[str, str]]]] = []
    sitemaps: list[str] = []
    current_agents: list[str] = []
    current_rules: list[tuple[str, str]] = []
    last_was_agent = False

    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, _, value = line.partition(":")
        key, value = key.strip().lower(), value.strip()
        if key == "sitemap":
            if value:
                sitemaps.append(value)
            continue
        if key == "user-agent":
            if not last_was_agent and (current_agents or current_rules):
                groups.append((current_agents, current_rules))
                current_agents, current_rules = [], []
            current_agents.append(value.lower())
            last_was_agent = True
            continue
        last_was_agent = False
        if key in ("allow", "disallow", "crawl-delay"):
            current_rules.append((key, value))
    if current_agents or current_rules:
        groups.append((current_agents, current_rules))

    def matches(agent: str) -> bool:
        return agent != "*" and agent == token

    selected = [rules for agents, rules in groups if any(matches(a) for a in agents)]
    if not selected:
        selected = [rules for agents, rules in groups if "*" in agents]

    robots = Robots(sitemaps=sitemaps)
    for rules in selected:
        for key, value in rules:
            if key == "crawl-delay":
                try:
                    robots.crawl_delay = float(value)
                except ValueError:
                    pass
            elif value:  # empty Disallow means "allow everything"
                robots.rules.append(Rule(allow=(key == "allow"), pattern=value, regex=_compile(value)))
    return robots
