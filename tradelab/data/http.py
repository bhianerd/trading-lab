"""Tiny cached HTTP helper (stdlib only, honours HTTPS_PROXY)."""
from __future__ import annotations

import hashlib
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

CACHE = Path(__file__).resolve().parents[2] / "data" / "cache"
UA = "tradelab-backtest/0.1 (research; read-only public data)"
_lock = threading.Lock()
_last: dict = {}
# Minimum gap between requests to one host, across all threads (stay well under public rate limits).
MIN_GAP = {"api.elections.kalshi.com": 0.25}
DEFAULT_GAP = 0.05


def _throttle(url: str):
    host = urllib.parse.urlsplit(url).hostname or ""
    gap = MIN_GAP.get(host, DEFAULT_GAP)
    with _lock:
        now = time.monotonic()
        nxt = max(now, _last.get(host, 0.0) + gap)
        _last[host] = nxt
    if nxt > now:
        time.sleep(nxt - now)


def _cache_path(url: str, suffix: str) -> Path:
    h = hashlib.sha256(url.encode()).hexdigest()[:24]
    return CACHE / f"{h}{suffix}"


def get_bytes(url: str, *, cache: bool = True, retries: int = 8, missing_ok: bool = False) -> bytes | None:
    """GET a URL, caching the body on disk. Returns None on 404 when missing_ok."""
    path = _cache_path(url, ".bin")
    if cache and path.exists():
        data = path.read_bytes()
        return None if data == b"__404__" else data
    path.parent.mkdir(parents=True, exist_ok=True)
    last = None
    for attempt in range(retries):
        try:
            _throttle(url)
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30 if retries <= 3 else 60) as r:
                data = r.read()
            if cache:
                tmp = path.with_suffix(f".{threading.get_ident()}.tmp")
                tmp.write_bytes(data)
                tmp.replace(path)
            return data
        except urllib.error.HTTPError as e:
            if e.code == 404 and missing_ok:
                if cache:
                    path.write_bytes(b"__404__")
                return None
            if e.code == 429 or e.code >= 500:
                ra = e.headers.get("Retry-After") if e.headers else None
                try:
                    wait = float(ra) if ra else min(2 ** attempt, 30)
                except ValueError:
                    wait = min(2 ** attempt, 30)
                time.sleep(wait)
                last = e
                continue
            last = e
            if 400 <= e.code < 500:
                break
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            last = e
            time.sleep(1 + 2 * attempt)
    raise RuntimeError(f"GET failed for {url}: {last}")


def get_json(url: str, *, cache: bool = True, missing_ok: bool = False):
    data = get_bytes(url, cache=cache, missing_ok=missing_ok)
    return None if data is None else json.loads(data)
