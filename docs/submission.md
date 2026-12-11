# Submission pack — Salary or Gamble?

Repo: _(blank — user creates)_
X thread: _(blank — user posts; tag @coingecko_api and @superteam)_
Demo video: _(blank — user uploads, ≤3 min, anyone-with-link)_

## Demo script (≤3 min)

1. **0:00–0:25 — The problem.** "Crypto job offers quote token salaries.
   Nobody stress-tests them. Is it a salary, or a gamble?"
2. **0:25–1:10 — The verdict.** Paste `$800/month in JUP, 6-month cliff,
   monthly vesting`, floors $600/£470. Memo lands: $800/£620 today, median
   month $814/£631, worst month $467/£368, worst 30-day fall −42%, below the
   $600 floor in 10% of past months. Token verified on Solana, contract shown.
3. **1:10–1:40 — The refusal.** Delete the vesting term. Agent refuses:
   "A salary you cannot sell for 6 months is a different salary — I will not
   give a verdict without this." Then paste a fake ticker: refused again,
   unverifiable on Solana. "It would rather say nothing than guess."
4. **1:40–2:15 — Negotiation script.** Questions tied to measured risks:
   price-fixing date, cliff vs stablecoin portion, review clause at the
   measured −42%.
5. **2:15–2:50 — The watcher.** Register the offer + floor + payday.
   Simulation replay: 366 real days, 3 alerts, 363 silent days.
   "It only speaks when your salary crosses your floor."
6. **2:50–3:00 — Close.** "Past behaviour, not a forecast. Data by CoinGecko.
   Salary or gamble? Now you know before you sign."

## Superteam fields (paste-ready)

**Project name:** Salary or Gamble?

**Track:** AI Agents

**One-liner:** An agent that stress-tests crypto job offers — what a token
salary has historically behaved like in USD and GBP — and refuses a verdict
when the offer hides its denomination or vesting terms.

**Description:** Candidates paste a token-salary offer (e.g. "$800/month in
JUP, 6-month cliff"). The agent parses amount, denomination, vesting and
cadence; verifies the token is actually on Solana via CoinGecko platform data;
pulls 365 days of USD and GBP price history; and computes backward-looking
stress statistics — current value, median/worst monthly outcomes, worst 30-day
and cliff-length falls, share of past months below the user's floor, and
payday size vs 24h volume. Output is a one-page offer memo plus a negotiation
script where every question cites a measured risk. A watcher then re-values
the offer until payday and alerts only on floor-crossing. Groundedness is the
product: missing denomination, missing vesting, or an unverifiable/ambiguous
token produces a refusal with specific questions, never a guessed verdict.
Past behaviour, not a forecast; not financial advice.

**How CoinGecko API is used:** Sole data source. /search for exact-symbol
resolution; /coins/{id} platform data to verify a Solana contract address;
market_chart (365d, USD + GBP) for all stress statistics; /coins/markets for
24h volume/market-cap liquidity check. Cached 1h; "Data by CoinGecko"
attribution on memo, card and UI.

**How Solana is used:** Only Solana tokens are evaluated — verification
requires a Solana contract address in CoinGecko platform data, displayed on
the memo (worked example: JUP). Non-Solana/unverifiable tokens are refused.

**Team:** Ajayi Samuel Tomiwa — X @Blockventis _(confirm before submitting)_
