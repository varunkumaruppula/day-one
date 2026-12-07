"""SEC EDGAR client: identity, rate limit, host allowlist and a disk cache.

The SEC's fair-access rules ask every automated client to declare a User-Agent with a
name and an email, to stay under 10 requests per second, and to download only what it
needs. This client enforces all three, and refuses to talk to any host except the SEC's.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from pathlib import Path
from typing import Any

import httpx

from .links import archive_url, filing_index_url

__all__ = ["SecClient", "HostNotAllowed", "SecError", "archive_url", "filing_index_url"]

ALLOWED_HOSTS = frozenset({"www.sec.gov", "data.sec.gov", "efts.sec.gov"})
MAX_REQUESTS_PER_SECOND = 8.0  # the SEC limit is 10; stay safely under it

TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
COMPANYFACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"


class HostNotAllowed(RuntimeError):
    """Raised when code tries to reach a host outside the allowlist."""


class SecError(RuntimeError):
    """Raised when the SEC returns an error we cannot recover from."""


def _env(*names: str) -> str:
    """First environment value that is set and is not an unexpanded ${...} placeholder."""
    for name in names:
        value = os.environ.get(name, "").strip()
        if value and "${" not in value:
            return value
    return ""


def default_data_dir() -> Path:
    """Where caches, runs and reports live. Plugin data dir first, then home."""
    root = _env("DAYONE_DATA_DIR", "CLAUDE_PLUGIN_DATA")
    return Path(root) if root else Path.home() / ".dayone"


class SecClient:
    """A polite, cached, allowlisted HTTP client for SEC EDGAR."""

    def __init__(
        self,
        identity: str | None = None,
        cache_dir: str | Path | None = None,
        max_rps: float = MAX_REQUESTS_PER_SECOND,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        identity = (identity or _env("DAYONE_EDGAR_IDENTITY", "EDGAR_IDENTITY")).strip()
        if "@" not in identity or len(identity.split()) < 2:
            raise ValueError(
                "Set EDGAR_IDENTITY to 'Your Name your.email@example.com'. "
                "The SEC asks every automated client to identify itself."
            )
        self.identity = identity
        self.cache_dir = Path(cache_dir) if cache_dir else default_data_dir() / "cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._min_interval = 1.0 / max_rps
        self._lock = threading.Lock()
        self._last_request = 0.0
        self.requests_made = 0
        self.cache_hits = 0
        self._http = httpx.Client(
            headers={"User-Agent": identity, "Accept-Encoding": "gzip, deflate"},
            timeout=httpx.Timeout(30.0),
            follow_redirects=True,
            transport=transport,
            event_hooks={"request": [self._check_host]},
        )

    # -- safety -----------------------------------------------------------------
    @staticmethod
    def _check_host(request: httpx.Request) -> None:
        # Runs before every request, including redirects.
        if request.url.host not in ALLOWED_HOSTS:
            raise HostNotAllowed(f"Blocked request to {request.url.host}: only SEC hosts allowed")

    def _throttle(self) -> None:
        with self._lock:
            wait = self._last_request + self._min_interval - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            self._last_request = time.monotonic()

    # -- cache ------------------------------------------------------------------
    def _cache_path(self, url: str) -> Path:
        return self.cache_dir / (hashlib.sha256(url.encode()).hexdigest() + ".json")

    def _read_cache(self, url: str, max_age_days: float | None) -> str | None:
        path = self._cache_path(url)
        if not path.exists():
            return None
        entry = json.loads(path.read_text(encoding="utf-8"))
        if max_age_days is not None and time.time() - entry["fetched_at"] > max_age_days * 86400:
            return None
        self.cache_hits += 1
        return str(entry["text"])

    def _write_cache(self, url: str, text: str) -> None:
        entry = {"url": url, "fetched_at": time.time(), "text": text}
        tmp = self._cache_path(url).with_suffix(".tmp")
        tmp.write_text(json.dumps(entry), encoding="utf-8")
        tmp.replace(self._cache_path(url))

    # -- fetch ------------------------------------------------------------------
    def get_text(self, url: str, max_age_days: float | None = None) -> str:
        """GET a URL as text. max_age_days=None caches forever (filings never change)."""
        host = httpx.URL(url).host
        if host not in ALLOWED_HOSTS:
            raise HostNotAllowed(f"Blocked request to {host}: only SEC hosts allowed")
        cached = self._read_cache(url, max_age_days)
        if cached is not None:
            return cached
        for attempt in range(4):
            self._throttle()
            self.requests_made += 1
            response = self._http.get(url)
            if response.status_code in (429, 503):
                time.sleep(2**attempt)  # back off politely, then retry
                continue
            if response.status_code == 404:
                raise SecError(f"Not found on sec.gov: {url}")
            response.raise_for_status()
            self._write_cache(url, response.text)
            return response.text
        raise SecError(f"SEC kept rate-limiting {url}; try again later")

    def get_json(self, url: str, max_age_days: float | None = None) -> Any:
        return json.loads(self.get_text(url, max_age_days))

    # -- endpoints --------------------------------------------------------------
    def tickers(self) -> dict[str, dict[str, Any]]:
        """Ticker -> {cik, title}, from the SEC's public ticker file."""
        raw = self.get_json(TICKERS_URL, max_age_days=7)
        return {
            row["ticker"].upper(): {"cik": int(row["cik_str"]), "title": row["title"]}
            for row in raw.values()
        }

    def submissions(self, cik: int) -> dict[str, Any]:
        result: dict[str, Any] = self.get_json(SUBMISSIONS_URL.format(cik=int(cik)), max_age_days=1)
        return result

    def companyfacts(self, cik: int) -> dict[str, Any]:
        url = COMPANYFACTS_URL.format(cik=int(cik))
        result: dict[str, Any] = self.get_json(url, max_age_days=1)
        return result

    def document(self, cik: int, accn: str, doc: str) -> str:
        return self.get_text(archive_url(cik, accn, doc), max_age_days=None)

    def close(self) -> None:
        self._http.close()
