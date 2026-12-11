"""CoinGecko client. Key (if any) comes from the COINGECKO_API_KEY env var only.

With a key: Pro API host + x-cg-pro-api-key header.
Without:    public api.coingecko.com (keyless, rate-limited).
Responses are cached on disk (default 1h) to save credits. No key is ever
written to disk, logs, or output.
"""
import hashlib
import json
import os
import time
import urllib.parse
import urllib.request

CACHE_DIR = os.path.join(os.path.dirname(__file__), "..", "cache")
CACHE_TTL = 3600


class CoinGeckoError(Exception):
    pass


def _get(path, params=None):
    params = params or {}
    cache_key = hashlib.sha256((path + json.dumps(params, sort_keys=True)).encode()).hexdigest()[:24]
    cache_file = os.path.join(CACHE_DIR, cache_key + ".json")
    if os.path.exists(cache_file) and time.time() - os.path.getmtime(cache_file) < CACHE_TTL:
        with open(cache_file) as f:
            return json.load(f)

    key = os.environ.get("COINGECKO_API_KEY", "").strip()
    host = "https://pro-api.coingecko.com/api/v3" if key else "https://api.coingecko.com/api/v3"
    url = host + path + ("?" + urllib.parse.urlencode(params) if params else "")
    req = urllib.request.Request(url, headers={"Accept": "application/json",
                                                "User-Agent": "salary-or-gamble/1.0"})
    if key:
        req.add_header("x-cg-pro-api-key", key)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read().decode())
    except Exception as e:  # HTTPError, URLError, timeout, bad JSON
        raise CoinGeckoError(f"CoinGecko request failed for {path}: {e}") from e

    os.makedirs(CACHE_DIR, exist_ok=True)
    with open(cache_file, "w") as f:
        json.dump(body, f)
    return body


def search_coins(query):
    return _get("/search", {"query": query}).get("coins", [])


def coin_platforms(coin_id):
    body = _get(f"/coins/{coin_id}", {"localization": "false", "tickers": "false",
                                       "market_data": "false", "community_data": "false",
                                       "developer_data": "false"})
    return body.get("platforms", {}) or {}


def market_chart(coin_id, vs_currency, days=365):
    body = _get(f"/coins/{coin_id}/market_chart",
                {"vs_currency": vs_currency, "days": days, "interval": "daily"})
    prices = body.get("prices", [])
    if not prices:
        raise CoinGeckoError(f"No {vs_currency.upper()} price history returned for {coin_id}")
    return [(int(ts), float(p)) for ts, p in prices]  # [(epoch_ms, price), ...]


def market_snapshot(coin_id):
    rows = _get("/coins/markets", {"vs_currency": "usd", "ids": coin_id})
    if not rows:
        raise CoinGeckoError(f"No market snapshot returned for {coin_id}")
    return rows[0]
