"""Watcher: re-values a registered offer and alerts ONLY on floor-crossing.

Silence is the default. State lives in data/watchers.json; alerts append to
data/alerts.log (and print). Telegram delivery is a documented extension —
the alert decision logic is identical either way.

Run once:      python3 src/watcher.py check
Simulate:      python3 src/watcher.py simulate   (replays real price history
               through the same logic to prove alert/silence behaviour)
Schedule:      cron / Task Scheduler calling `check` daily is enough.
"""
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(__file__))
from agent import parse_offer, resolve_solana_token  # noqa: E402
from coingecko_client import market_chart  # noqa: E402

DATA = os.path.join(os.path.dirname(__file__), "..", "data")
STORE = os.path.join(DATA, "watchers.json")
LOG = os.path.join(DATA, "alerts.log")


def _load():
    if os.path.exists(STORE):
        with open(STORE) as f:
            return json.load(f)
    return []


def _save(rows):
    os.makedirs(DATA, exist_ok=True)
    with open(STORE, "w") as f:
        json.dump(rows, f, indent=2)


def register(offer_text, floor_usd, payday):
    offer = parse_offer(offer_text)               # refuses incomplete offers
    coin = resolve_solana_token(offer["ticker"])  # refuses unverifiable tokens
    rows = _load()
    # For fiat-denominated offers the payday value is fixed by definition, so
    # the watcher tracks the token bundle today's salary would buy — i.e.
    # what holding from payday to sale would be worth. Labelled as such.
    price_now = market_chart(coin["id"], "usd", days=2)[-1][1]
    tokens = offer["amount"] if offer["denomination"] == "token" \
        else offer["amount"] / price_now
    row = {"id": len(rows) + 1, "offer_text": offer_text, "offer": offer,
           "coin_id": coin["id"], "floor_usd": floor_usd, "payday": payday,
           "tokens_watched": tokens,
           "state": "above", "registered": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    rows.append(row)
    _save(rows)
    return row


def salary_value_usd(row, price_usd):
    return row["tokens_watched"] * price_usd


def decide(row, value_usd):
    """Pure alert logic: alert only on the crossing, never repeatedly."""
    if value_usd is None:
        return None
    if value_usd < row["floor_usd"] and row["state"] == "above":
        row["state"] = "below"
        return (f"ALERT: salary value ${value_usd:,.0f} crossed below your "
                f"${row['floor_usd']:,.0f} floor (payday {row['payday']}).")
    if value_usd >= row["floor_usd"]:
        row["state"] = "above"
    return None


def check():
    rows, alerts = _load(), []
    for row in rows:
        price = market_chart(row["coin_id"], "usd", days=2)[-1][1]
        msg = decide(row, salary_value_usd(row, price))
        if msg:
            alerts.append(msg)
    _save(rows)
    if alerts:
        os.makedirs(DATA, exist_ok=True)
        with open(LOG, "a") as f:
            for a in alerts:
                f.write(f"{datetime.now(timezone.utc).isoformat(timespec='seconds')} {a}\n")
    return alerts  # empty list = silence, by design


def simulate(offer_text="$800/month in JUP, 6-month cliff, monthly vesting",
             floor_usd=600):
    """Replay the real past year through decide() on a fixed-token equivalent.

    Uses a fixed token count (today's $800 worth) so the value actually moves;
    proves alerts fire on crossings and stay silent otherwise.
    """
    offer = parse_offer(offer_text)
    coin = resolve_solana_token(offer["ticker"])
    prices = market_chart(coin["id"], "usd")
    tokens = offer["amount"] / prices[-1][1]
    row = {"tokens_watched": tokens, "floor_usd": floor_usd,
           "payday": "simulation", "state": "above"}
    events = []
    for ts, p in prices:
        msg = decide(row, tokens * p)
        if msg:
            day = datetime.fromtimestamp(ts / 1000, tz=timezone.utc).strftime("%d %b %Y")
            events.append(f"{day}: {msg}")
    return {"days_replayed": len(prices), "alerts_fired": len(events),
            "silent_days": len(prices) - len(events), "events": events[:10]}


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    if cmd == "check":
        out = check()
        print("\n".join(out) if out else "No floor crossings. Silence.")
    elif cmd == "simulate":
        print(json.dumps(simulate(), indent=2))
