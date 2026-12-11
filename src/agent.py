"""Salary or Gamble? — token-salary stress-test agent.

Groundedness rules (the product, not decoration):
- If denomination or vesting is missing/ambiguous, REFUSE a verdict and ask.
- Verify the token is on Solana via CoinGecko platform data; if it cannot be
  verified, or the ticker is ambiguous, stop. Never guess.
- Backward-looking statistics only. Past behaviour, not a forecast.
- Every figure carries its source and timestamp. No financial advice.
"""
import re
import statistics
from datetime import datetime, timezone

from coingecko_client import (CoinGeckoError, coin_platforms, market_chart,
                              market_snapshot, search_coins)

FIAT = {"USD", "GBP", "EUR", "NGN", "USDT", "USDC"}
CADENCES = [("weekly", r"\b(week|weekly)\b"), ("monthly", r"\b(month|monthly)\b"),
            ("quarterly", r"\b(quarter|quarterly)\b"),
            ("annually", r"\b(year|annual|annually|per annum)\b")]


class Refusal(Exception):
    """The agent declines to give a verdict and says exactly what is missing."""
    def __init__(self, missing, questions):
        self.missing = missing
        self.questions = questions
        super().__init__("; ".join(missing))


# ---------------------------------------------------------------- parsing

def parse_offer(text):
    """Parse a pasted offer. Returns dict; raises Refusal on missing terms."""
    raw = text.strip()
    t = " " + raw.lower() + " "
    missing, questions = [], []

    # Token ticker: "in JUP", "of JUP", "(JUP)", "5,000 JUP"
    ticker = None
    for pat in (r"\(([A-Z]{2,10})\)", r"\bin\s+([A-Z]{2,10})\b",
                r"[\d,]+\s+([A-Z]{2,10})\b", r"\b([A-Z]{2,10})\s+tokens?\b"):
        m = re.search(pat, raw)
        if m and m.group(1) not in FIAT:
            ticker = m.group(1)
            break
    if not ticker:
        missing.append("token ticker")
        questions.append("Which token is the salary paid in? (ticker, e.g. JUP, SOL)")

    # Amount + denomination
    amount = currency = denomination = None
    m = re.search(r"([$£])\s*([\d,]+(?:\.\d+)?)\s*(k)?", raw)
    m2 = re.search(r"([\d,]+(?:\.\d+)?)\s*(usd|gbp|dollars?|pounds?)\b", t)
    m3 = re.search(r"([\d,]+(?:\.\d+)?)\s+([A-Z]{2,10})\b", raw)
    if m:
        amount = float(m.group(2).replace(",", "")) * (1000 if m.group(3) else 1)
        currency = "USD" if m.group(1) == "$" else "GBP"
        denomination = "fiat"          # "$800/month in JUP": fiat value, paid in token
    elif m2:
        amount = float(m2.group(1).replace(",", ""))
        currency = "GBP" if m2.group(2) in ("gbp", "pound", "pounds") else "USD"
        denomination = "fiat"
    elif m3 and ticker and m3.group(2) == ticker:
        amount = float(m3.group(1).replace(",", ""))
        denomination = "token"         # "5,000 JUP/month": fixed token count
    if amount is None:
        missing.append("salary amount and denomination")
        questions.append("Is the salary a fiat amount paid in tokens (e.g. $800/month "
                         "in JUP) or a fixed token count (e.g. 5,000 JUP/month)? "
                         "The risk is completely different, so I will not guess.")

    # Vesting / cliff / liquidity
    vesting = None
    cliff_m = re.search(r"(\d+)[-\s]?month\s+cliff", t)
    vest_m = re.search(r"vest(?:ing|s|ed)?\s+(?:over\s+)?(\d+)\s*(month|year)", t)
    if cliff_m:
        vesting = {"cliff_months": int(cliff_m.group(1)),
                   "vest_months": int(vest_m.group(1)) * (12 if vest_m and vest_m.group(2) == "year" else 1)
                   if vest_m else None}
    elif vest_m:
        vesting = {"cliff_months": 0,
                   "vest_months": int(vest_m.group(1)) * (12 if vest_m.group(2) == "year" else 1)}
    elif re.search(r"\b(no vesting|immediately liquid|fully liquid|liquid on (receipt|payment)|"
                   r"no cliff|unlocked)\b", t):
        vesting = {"cliff_months": 0, "vest_months": 0}
    if vesting is None:
        missing.append("vesting / cliff terms")
        questions.append("What are the vesting terms — cliff, vesting period, or is it "
                         "liquid on receipt? A salary you cannot sell for 6 months is "
                         "a different salary, so I will not give a verdict without this.")

    cadence = next((name for name, pat in CADENCES if re.search(pat, t)), None)
    if cadence is None:
        cadence = "monthly (assumed — not stated in the offer)"

    if missing:
        raise Refusal(missing, questions)
    return {"raw": raw, "ticker": ticker, "amount": amount, "currency": currency,
            "denomination": denomination, "vesting": vesting, "cadence": cadence}


# ------------------------------------------------------------- resolution

def resolve_solana_token(ticker):
    """Verify ticker -> CoinGecko coin with a Solana platform address.

    Exact-symbol matches only. Multiple exact matches that are all on Solana
    with meaningful rank = ambiguous -> Refusal. No Solana match -> Refusal.
    """
    try:
        hits = [c for c in search_coins(ticker) if c.get("symbol", "").upper() == ticker]
    except CoinGeckoError as e:
        raise Refusal(["token verification"], [f"CoinGecko search failed ({e}). "
                                               "I cannot verify the token, so no verdict."])
    if not hits:
        raise Refusal([f"token {ticker} not found"],
                      [f"No CoinGecko coin has the exact symbol {ticker}. "
                       "Check the ticker — I will not guess which token you mean."])
    verified = []
    for c in hits[:6]:
        try:
            platforms = coin_platforms(c["id"])
        except CoinGeckoError:
            continue
        if platforms.get("solana"):
            verified.append({**c, "solana_address": platforms["solana"]})
    if not verified:
        names = ", ".join(f"{c['name']} ({c['id']})" for c in hits[:4])
        raise Refusal([f"{ticker} not verified on Solana"],
                      [f"Found {names}, but none has a Solana contract address on "
                       "CoinGecko. This tool only stress-tests Solana tokens, and "
                       "I will not assume a bridged/wrapped equivalent."])
    ranked = [v for v in verified if v.get("market_cap_rank")]
    if len(ranked) > 1:
        names = ", ".join(f"{v['name']} (rank {v['market_cap_rank']})" for v in ranked)
        raise Refusal([f"ticker {ticker} is ambiguous on Solana"],
                      [f"Several Solana tokens use {ticker}: {names}. "
                       "Which one is in your offer?"])
    return verified[0]


# ------------------------------------------------------------ stress test

def _rolling_drop(prices, window=30):
    """Worst peak-to-end change over any `window`-day span. Returns (ratio, start_i)."""
    worst, worst_i = 1.0, 0
    for i in range(len(prices) - window):
        ratio = prices[i + window][1] / prices[i][1]
        if ratio < worst:
            worst, worst_i = ratio, i
    return worst, worst_i


def _fmt_date(epoch_ms):
    return datetime.fromtimestamp(epoch_ms / 1000, tz=timezone.utc).strftime("%d %b %Y")


def stress_test(offer, coin, floor_usd=None, floor_gbp=None):
    """Backward-looking stress test in USD and GBP. No forecasts."""
    series = {ccy: market_chart(coin["id"], ccy.lower()) for ccy in ("USD", "GBP")}
    snap = market_snapshot(coin["id"])
    out = {"coin": {k: coin.get(k) for k in ("id", "name", "symbol", "market_cap_rank",
                                              "solana_address")},
           "offer": offer, "as_of": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "history_days": {c: len(s) for c, s in series.items()},
           "volume_24h_usd": snap.get("total_volume"),
           "market_cap_usd": snap.get("market_cap"), "currencies": {}}
    floors = {"USD": floor_usd, "GBP": floor_gbp}
    cliff_days = offer["vesting"]["cliff_months"] * 30

    for ccy, prices in series.items():
        now = prices[-1][1]
        # Token count implied today, and the salary's current fiat value.
        if offer["denomination"] == "token":
            tokens = offer["amount"]
            current = tokens * now
        else:
            # fiat-denominated: convert offer currency -> this currency via token price ratio
            base_now = series[offer["currency"]][-1][1]
            tokens = offer["amount"] / base_now
            current = tokens * now

        # Monthly outcomes if history repeated:
        #  fixed-token: value on each past day as if it were payday.
        #  fiat-denominated: amount is fixed on payday; risk is the 30 days
        #  until you can/choose to sell -> value = current * p[t+30]/p[t].
        if offer["denomination"] == "token":
            outcomes = [tokens * p for _, p in prices]
        else:
            outcomes = [current * prices[i + 30][1] / prices[i][1]
                        for i in range(len(prices) - 30)]
        worst_ratio, wi = _rolling_drop(prices, 30)
        entry = {
            "token_price_now": now,
            "tokens_per_payday_at_today_price": tokens,
            "current_salary_value": current,
            "worst_30d_drop_pct": (worst_ratio - 1) * 100,
            "worst_30d_window": f"{_fmt_date(prices[wi][0])} → {_fmt_date(prices[wi + 30][0])}",
            "salary_if_worst_30d_repeated": current * worst_ratio,
            "median_monthly_outcome": statistics.median(outcomes),
            "worst_monthly_outcome": min(outcomes),
            "best_monthly_outcome": max(outcomes),
            "windows_tested": len(outcomes),
        }
        if cliff_days >= 30 and len(prices) > cliff_days:
            cr, ci = _rolling_drop(prices, cliff_days)
            entry["cliff"] = {"days": cliff_days, "worst_drop_pct": (cr - 1) * 100,
                              "window": f"{_fmt_date(prices[ci][0])} → "
                                        f"{_fmt_date(prices[ci + cliff_days][0])}",
                              "salary_if_repeated": current * cr}
        if floors[ccy]:
            below = sum(1 for o in outcomes if o < floors[ccy])
            entry["floor"] = {"floor": floors[ccy], "windows_below": below,
                              "share_below_pct": 100 * below / len(outcomes)}
        out["currencies"][ccy] = entry

    usd = out["currencies"]["USD"]
    if out["volume_24h_usd"]:
        out["salary_vs_volume_pct"] = 100 * usd["current_salary_value"] / out["volume_24h_usd"]
    out["negotiation"] = negotiation_script(offer, out)
    return out


def negotiation_script(offer, result):
    """Questions tied to measured risks — not generic advice."""
    usd, gbp = result["currencies"]["USD"], result["currencies"]["GBP"]
    sym = result["coin"]["symbol"].upper()
    qs = []
    if offer["denomination"] == "token":
        qs.append((f"Can the salary be denominated in {offer['currency'] or 'USD'} and paid "
                   f"in {sym}, rather than a fixed token count?",
                   f"A fixed count meant a median monthly outcome of "
                   f"${usd['median_monthly_outcome']:,.0f} / £{gbp['median_monthly_outcome']:,.0f} "
                   f"over the past year, with a worst month of "
                   f"${usd['worst_monthly_outcome']:,.0f} / £{gbp['worst_monthly_outcome']:,.0f}."))
    else:
        qs.append(("On what date and at what price source is the token amount fixed?",
                   f"If you sell 30 days after payday, the worst 30-day move of the past "
                   f"year ({usd['worst_30d_drop_pct']:.0f}%, {usd['worst_30d_window']}) would "
                   f"have cut the salary to ${usd['salary_if_worst_30d_repeated']:,.0f}."))
    if offer["vesting"]["cliff_months"]:
        c = usd.get("cliff")
        qs.append((f"Can the {offer['vesting']['cliff_months']}-month cliff be shortened, "
                   "or part of the salary paid in stablecoins during it?",
                   (f"Over the worst {c['days']}-day window of the past year the token fell "
                    f"{abs(c['worst_drop_pct']):.0f}% ({c['window']}) — locked pay would have "
                    f"shrunk to ${c['salary_if_repeated']:,.0f} before you could sell.")
                   if c else "Locked pay carries full price risk with no exit."))
    qs.append(("Is a stablecoin (USDC) option available for part or all of the salary?",
               "It removes the token-price risk measured above entirely for that portion."))
    qs.append(("Is there a review clause if the token falls more than an agreed %?",
               f"The token's worst 30-day drop in the past year was "
               f"{abs(usd['worst_30d_drop_pct']):.0f}% — a trigger clause prices that risk "
               "explicitly instead of leaving it with you."))
    if result.get("salary_vs_volume_pct") is not None:
        qs.append(("When exactly is payday, and is payment on-chain to my own wallet?",
                   f"Your salary is {result['salary_vs_volume_pct']:.3f}% of 24h trading "
                   "volume, so selling should be feasible — timing still matters on "
                   "thin days."))
    return [{"question": q, "because": b} for q, b in qs]


def analyse(text, floor_usd=None, floor_gbp=None):
    """Full pipeline. Raises Refusal; returns stress-test dict."""
    offer = parse_offer(text)
    coin = resolve_solana_token(offer["ticker"])
    return stress_test(offer, coin, floor_usd, floor_gbp)
