# Salary or Gamble?

**Is that token salary a salary — or a gamble?** Paste a crypto job offer
(e.g. *"$800/month in JUP, 6-month cliff, monthly vesting"*) and this agent
stress-tests what that salary has historically behaved like in **USD and GBP**:
current value, median and worst monthly outcomes over the past year, the worst
30-day fall, how often it would have dropped below your floor, and whether one
payday is sellable against 24h trading volume. It then drafts the negotiation
questions the numbers justify, and can watch the offer until payday — alerting
only if its value crosses your floor. Silence otherwise.

Built for the CoinGecko × Superteam **Long Tail** hackathon, **AI Agents** track.

![Worked example card](examples/worked-example-card.png)

## The refusal is the feature

Most agents always answer. This one refuses when answering would require guessing:

- **Denomination missing?** "$800/month in JUP" and "5,000 JUP/month" are
  completely different risks. If the offer doesn't say which, no verdict —
  the agent asks.
- **Vesting missing?** Pay you cannot sell for 6 months is a different salary.
  No vesting terms, no verdict.
- **Token unverifiable on Solana?** The agent checks CoinGecko platform data
  for a Solana contract address. No address, ambiguous ticker, or unknown
  symbol → it stops and says so. It never assumes a wrapped equivalent.

Every figure is backward-looking, sourced, and timestamped: *past behaviour,
not a forecast.* This is a stress test, not financial advice.

## Worked example (live data, 11 Dec 2026)

Offer: **$800/month in JUP, 6-month cliff** · floors $600 / £470

| | USD | GBP |
|---|---|---|
| Salary today | $800 | £620 |
| Median monthly outcome (past year) | $814 | £631 |
| Worst monthly outcome | $467 | £368 |
| Worst 30-day fall | −42% (11 May → 10 Jun 2026) | −41% |
| Worst cliff-length (180-day) fall | −29% → $572 | −29% → £443 |
| Months below floor | 32 of 336 (10%) | 35 of 336 (10%) |

One payday is 0.002% of JUP's 24h volume ($36.6M) — sellable, timing permitting.
Full memo: [`examples/worked-example-memo.html`](examples/worked-example-memo.html)
(printable — browser print → PDF), data: `examples/worked-example.json`.

## Run it

```bash
python3 run.py            # → http://localhost:8765
```

Python 3.10+, standard library only (Pillow optional, for the PNG card).
Optional Pro API key (keyless public API works, rate-limited):

```bash
COINGECKO_API_KEY=your_key python3 run.py
```

Watcher (alerts only on floor-crossing; register via the web UI, then schedule):

```bash
python3 src/watcher.py check      # one check; prints nothing but silence if held
python3 src/watcher.py simulate   # replay the real past year through the alert logic
```

Simulation on the worked example: 366 days replayed, **3 alerts, 363 silent days**.
Telegram delivery is a drop-in extension: `watcher.check()` returns the alert
strings; send them with any bot token. The decision logic does not change.

## How CoinGecko API is used

CoinGecko is the agent's only data source — every number in the memo comes from it:

- `GET /search?query=<ticker>` — exact-symbol resolution (never fuzzy-guessed).
- `GET /coins/{id}` — `platforms.solana` contract address verifies the token is
  actually on Solana before any verdict.
- `GET /coins/{id}/market_chart?vs_currency=usd|gbp&days=365&interval=daily` —
  366 daily prices per currency drive all stress statistics.
- `GET /coins/markets?vs_currency=usd&ids=<id>` — 24h volume and market cap for
  the liquidity check.

Responses are cached on disk for 1 hour to save credits. Attribution
("Data by CoinGecko") appears on the memo, the card, and the web UI.

## How Solana is used

The agent only stress-tests **Solana tokens**: verification requires a Solana
contract address in CoinGecko's platform data (shown on the memo), and the
worked example (JUP, `JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN`) is a native
Solana token. Offers in non-Solana or unverifiable tokens are refused, not
approximated. The salary being evaluated is paid on Solana; the liquidity check
measures whether a payday can realistically be sold.

## Methodology & honesty notes

- **Fixed token count** ("5,000 JUP/month"): monthly outcomes are the salary's
  value on each day of the past year, as if it were payday.
- **Fiat-denominated** ("$800/month in JUP"): payday value is fixed by
  definition, so risk is modelled over the 30 days after payday (until you can
  or choose to sell): outcome = salary × price[t+30] / price[t], for every t.
- **Cliff**: worst fall over any cliff-length window in the past year, applied
  to today's salary value.
- **Floor share**: fraction of tested windows below your USD/GBP floor.
- GBP figures come from CoinGecko's GBP price series directly, not a manual
  FX conversion.
- Limits: daily prices only (intraday swings are worse); past year only;
  vesting schedules beyond cliff length are parsed but not tranche-modelled;
  tax, fees, and slippage are excluded and the memo says so by framing.
  Parser covers common offer phrasings; anything it cannot parse confidently
  triggers a refusal question rather than a guess.

## Layout

```
run.py                  web UI + API (one command)
src/agent.py            parser, Solana verification, stress test, negotiation script
src/coingecko_client.py CoinGecko client (env key or keyless, cached)
src/memo.py             printable HTML memo + PNG card
src/watcher.py          floor-crossing watcher + history simulation
examples/               worked example (memo, card, JSON) from live data
docs/submission.md      demo script + Superteam fields
```

Data by CoinGecko.
