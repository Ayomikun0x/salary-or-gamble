"""Render the one-page offer memo as printable HTML and a shareable PNG card."""
import html
import os

SYM = {"USD": "$", "GBP": "£"}


def _money(ccy, v):
    return f"{SYM[ccy]}{v:,.0f}"


def verdict_line(result):
    usd = result["currencies"]["USD"]
    offer = result["offer"]
    drop = abs(usd["worst_30d_drop_pct"])
    if offer["denomination"] == "token":
        return (f"A fixed token salary: median month "
                f"{_money('USD', usd['median_monthly_outcome'])}, worst month "
                f"{_money('USD', usd['worst_monthly_outcome'])} over the past year.")
    return (f"A fiat salary paid in tokens: safe on payday, exposed after it. "
            f"The worst 30-day fall of the past year was {drop:.0f}% — holding a "
            f"month would have cut it to {_money('USD', usd['salary_if_worst_30d_repeated'])}.")


def memo_html(result):
    o, coin = result["offer"], result["coin"]
    rows = ""
    for ccy in ("USD", "GBP"):
        e = result["currencies"][ccy]
        floor = (f"<tr><td>Months below your {_money(ccy, e['floor']['floor'])} floor</td>"
                 f"<td>{e['floor']['windows_below']} of {e['windows_tested']} "
                 f"({e['floor']['share_below_pct']:.0f}%)</td></tr>") if "floor" in e else ""
        cliff = (f"<tr><td>Worst {e['cliff']['days']}-day (cliff-length) fall</td>"
                 f"<td>{e['cliff']['worst_drop_pct']:.0f}% ({e['cliff']['window']}) → "
                 f"{_money(ccy, e['cliff']['salary_if_repeated'])}</td></tr>") if "cliff" in e else ""
        rows += f"""<h3>{ccy}</h3><table>
        <tr><td>Salary value today</td><td>{_money(ccy, e['current_salary_value'])}</td></tr>
        <tr><td>Median monthly outcome (past year)</td><td>{_money(ccy, e['median_monthly_outcome'])}</td></tr>
        <tr><td>Worst monthly outcome</td><td>{_money(ccy, e['worst_monthly_outcome'])}</td></tr>
        <tr><td>Worst 30-day fall</td><td>{e['worst_30d_drop_pct']:.0f}% ({e['worst_30d_window']})
            → {_money(ccy, e['salary_if_worst_30d_repeated'])}</td></tr>{cliff}{floor}</table>"""
    qs = "".join(f"<li><b>{html.escape(q['question'])}</b><br>"
                 f"<span class='why'>Why: {html.escape(q['because'])}</span></li>"
                 for q in result["negotiation"])
    liq = (f"<p>Liquidity: one payday is {result['salary_vs_volume_pct']:.3f}% of 24h "
           f"trading volume (${result['volume_24h_usd']:,.0f}).</p>"
           if result.get("salary_vs_volume_pct") is not None else "")
    return f"""<!doctype html><html><head><meta charset="utf-8">
<title>Offer memo — {html.escape(coin['name'])}</title><style>
body{{font-family:Georgia,serif;max-width:760px;margin:40px auto;padding:0 24px;color:#1a1a1a;line-height:1.55}}
h1{{font-size:28px;margin-bottom:0}} .sub{{color:#555;margin-top:4px}}
table{{border-collapse:collapse;width:100%;margin:8px 0 20px}}
td{{border-bottom:1px solid #ddd;padding:7px 4px}} td:last-child{{text-align:right;font-weight:bold}}
.verdict{{background:#fff8e6;border-left:4px solid #d9a400;padding:14px 18px;font-size:18px}}
.why{{color:#555}} .foot{{color:#777;font-size:13px;border-top:1px solid #ddd;margin-top:28px;padding-top:12px}}
@media print{{body{{margin:0}}}}</style></head><body>
<h1>Salary or Gamble?</h1>
<p class="sub">Offer memo — {html.escape(o['raw'])}</p>
<p class="verdict">{html.escape(verdict_line(result))}</p>
<p>Token verified on Solana: <b>{html.escape(coin['name'])} ({coin['symbol'].upper()})</b>,
contract <code>{html.escape(coin['solana_address'] or '')}</code>,
market-cap rank {coin['market_cap_rank']}. Cadence: {html.escape(o['cadence'])}.
Denomination: {'fixed token count' if o['denomination'] == 'token' else o['currency'] + '-denominated, paid in token'}.
Vesting: {o['vesting']['cliff_months']}-month cliff{f", {o['vesting']['vest_months']}-month vest" if o['vesting']['vest_months'] else ''}.</p>
{rows}{liq}
<h3>Questions to ask before you sign</h3><ol>{qs}</ol>
<p class="foot">Past behaviour, not a forecast. Backward-looking statistics from
{result['history_days']['USD']} days of price history. This is a stress test, not
financial advice. Data by CoinGecko · generated {result['as_of']} UTC.</p>
</body></html>"""


def memo_png(result, path):
    """Simple shareable card (Pillow). The HTML memo is the full document."""
    from PIL import Image, ImageDraw, ImageFont
    W, H = 1200, 800
    img = Image.new("RGB", (W, H), (18, 20, 28))
    d = ImageDraw.Draw(img)
    def font(size, bold=False):
        for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold
                  else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",):
            if os.path.exists(p):
                return ImageFont.truetype(p, size)
        return ImageFont.load_default()
    usd, gbp = result["currencies"]["USD"], result["currencies"]["GBP"]
    d.text((60, 50), "Salary or Gamble?", font=font(52, True), fill=(255, 209, 102))
    d.text((60, 125), result["offer"]["raw"][:70], font=font(30), fill=(220, 220, 220))
    lines = [
        f"Salary today:  {_money('USD', usd['current_salary_value'])}   /   {_money('GBP', gbp['current_salary_value'])}",
        f"Median month (past year):  {_money('USD', usd['median_monthly_outcome'])}  /  {_money('GBP', gbp['median_monthly_outcome'])}",
        f"Worst month:  {_money('USD', usd['worst_monthly_outcome'])}  /  {_money('GBP', gbp['worst_monthly_outcome'])}",
        f"Worst 30-day fall: {usd['worst_30d_drop_pct']:.0f}%  →  {_money('USD', usd['salary_if_worst_30d_repeated'])}",
    ]
    if "floor" in usd:
        lines.append(f"Below your {_money('USD', usd['floor']['floor'])} floor: "
                     f"{usd['floor']['share_below_pct']:.0f}% of past months")
    y = 220
    for ln in lines:
        d.text((60, y), ln, font=font(34), fill=(240, 240, 240)); y += 70
    d.text((60, H - 110), "Past behaviour, not a forecast. Not financial advice.",
           font=font(26), fill=(160, 160, 160))
    d.text((60, H - 65), f"Data by CoinGecko · {result['as_of'][:10]}",
           font=font(26), fill=(160, 160, 160))
    img.save(path)
    return path
