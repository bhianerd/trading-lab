"""Point-in-time universe of Binance USD-M perpetuals, including ones later delisted.

Binance's public archive keeps the files of delisted contracts, so listing the archive
(not today's exchange info) avoids survivorship bias.
"""
from __future__ import annotations

import urllib.parse
import xml.etree.ElementTree as ET

import pandas as pd

from . import binance as B
from .http import get_bytes

LIST_URL = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
STABLES = {"USDC", "BUSD", "TUSD", "FDUSD", "DAI", "USDP", "PAX", "UST", "USDE", "EUR", "GBP", "AEUR", "USD1"}


def list_um_symbols() -> list[str]:
    syms, marker = [], ""
    ns = "{http://s3.amazonaws.com/doc/2006-03-01/}"
    for _ in range(50):
        q = {"delimiter": "/", "prefix": "data/futures/um/monthly/klines/"}
        if marker:
            q["marker"] = marker
        xml = get_bytes(f"{LIST_URL}?{urllib.parse.urlencode(q)}")
        root = ET.fromstring(xml)
        prefixes = [p.find(f"{ns}Prefix").text for p in root.findall(f"{ns}CommonPrefixes")]
        syms += [p.rstrip("/").split("/")[-1] for p in prefixes]
        truncated = (root.findtext(f"{ns}IsTruncated") or "false") == "true"
        if not truncated or not prefixes:
            break
        marker = root.findtext(f"{ns}NextMarker") or prefixes[-1]
    out = []
    for s in sorted(set(syms)):
        if not s.endswith("USDT") or not (s.isascii() and s.isalnum()):
            continue
        base = s[:-4]
        if base in STABLES or base.endswith(("UP", "DOWN", "BULL", "BEAR")):
            continue
        out.append(s)
    return out


def panel(symbols: list[str], start: str, end: str) -> dict[str, pd.DataFrame]:
    """Wide daily frames (date x symbol): close, quote volume."""
    closes, qv = {}, {}
    for s in symbols:
        k = B.klines(s, "1d", start, end, market="um")
        if k.empty:
            continue
        closes[s] = k["close"]
        qv[s] = k["quote_volume"]
    close = pd.DataFrame(closes).sort_index()
    return {"close": close, "qvol": pd.DataFrame(qv).reindex(close.index)}


def funding_panel(symbols: list[str], start: str, end: str, index: pd.DatetimeIndex) -> pd.DataFrame:
    out = {}
    for s in symbols:
        f = B.funding(s, start, end)
        if len(f):
            out[s] = f.groupby(f.index.floor("D")).sum()
    return pd.DataFrame(out).reindex(index)
