"""Tiny cached HTTP helper (stdlib only, honours HTTPS_PROXY)."""
from __future__ import annotations

import hashlib
import json
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

CACHE = Path(__file__).resolve().parents[2] / "data" / "cache"
UA = "tradelab-backtest/0.1 (research; read-only public data)"
_lock = threading.Lock()
_last = [0.0]
MIN_GAP = 0.08  # at most ~12 requests a second across all threads, well under public rate limits


def _throttle():
    with _lock:
        wait = _last[0] + MIN_GAP - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.monotonic()


def _cache_path(url: str, suffix: str) -> Path:
    h = hashlib.sha256(url.encode()).hexdigest()[:24]
    return CACHE / f"{h}{suffix}"


def get_bytes(url: str, *, cache: bool = True, retries: int = 4, missing_ok: bool = False) -> bytes | None:
    """GET a URL, caching the body on disk. Returns None on 404 when missing_ok."""
    path = _cache_path(url, ".bin")
    if cache and path.exists():
        data = path.read_bytes()
        return None if data == b"__404__" else data
    path.parent.mkdir(parents=True, exist_ok=True)
    last = None
    for attempt in range(retries):
        try:
            _throttle()
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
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
            if e.code == 429:
                time.sleep(2 + 3 * attempt)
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
