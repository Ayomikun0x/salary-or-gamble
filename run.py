#!/usr/bin/env python3
"""Salary or Gamble? — one command:  python3 run.py
Then open http://localhost:8765
Optional: COINGECKO_API_KEY=... python3 run.py   (Pro API; keyless works too)
"""
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))
from agent import Refusal, analyse          # noqa: E402
from memo import memo_html                   # noqa: E402
import watcher                               # noqa: E402

PAGE = """<!doctype html><html><head><meta charset="utf-8">
<title>Salary or Gamble?</title><style>
body{font-family:Georgia,serif;max-width:760px;margin:40px auto;padding:0 24px;color:#1a1a1a;line-height:1.55}
textarea{width:100%;height:90px;font-size:17px;padding:10px} input{font-size:16px;padding:8px}
button{background:#1a1a1a;color:#ffd166;border:0;padding:12px 22px;font-size:17px;cursor:pointer}
.refusal{background:#fdecec;border-left:4px solid #c0392b;padding:14px 18px}
.foot{color:#777;font-size:13px;margin-top:28px}</style></head><body>
<h1>Salary or Gamble?</h1>
<p>Paste a crypto job offer. The agent stress-tests what that salary has
historically behaved like in <b>USD and GBP</b> — past behaviour, not a forecast.
If the offer hides its denomination or vesting terms, it will refuse a verdict
and tell you what to ask. That refusal is the point.</p>
<textarea id="offer">$800/month in JUP, 6-month cliff, monthly vesting</textarea>
<p>Your floor — USD <input id="fusd" type="number" value="600" style="width:90px">
 GBP <input id="fgbp" type="number" value="470" style="width:90px"></p>
<button onclick="go()">Stress-test this offer</button>
<button onclick="watch()">Watch it until payday</button>
<input id="payday" type="date">
<div id="out" style="margin-top:24px"></div>
<p class="foot">Data by CoinGecko. Backward-looking statistics only.
Not financial advice.</p>
<script>
async function post(path, body){const r=await fetch(path,{method:'POST',
 headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
 return {status:r.status, data:await r.json()};}
async function go(){const {status,data}=await post('/api/analyse',
 {offer:offer.value, floor_usd:+fusd.value||null, floor_gbp:+fgbp.value||null});
 out.innerHTML = status===422
  ? `<div class="refusal"><h3>No verdict — the offer is missing terms.</h3>
     <p>Missing: ${data.missing.join(', ')}</p><ul>${data.questions.map(q=>`<li>${q}</li>`).join('')}</ul></div>`
  : data.html;}
async function watch(){const {status,data}=await post('/api/watch',
 {offer:offer.value, floor_usd:+fusd.value, payday:payday.value||'unspecified'});
 out.innerHTML = status===422
  ? `<div class="refusal"><h3>Cannot watch an incomplete offer.</h3>
     <ul>${data.questions.map(q=>`<li>${q}</li>`).join('')}</ul></div>`
  : `<p>Watching. You will hear nothing unless the salary value crosses
     $${data.floor_usd} before payday (${data.payday}). Silence means it held.</p>`;}
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json"):
        raw = body.encode() if isinstance(body, str) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        self._send(200, PAGE, "text/html; charset=utf-8")

    def do_POST(self):
        try:
            req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.path == "/api/analyse":
                result = analyse(req["offer"], req.get("floor_usd"), req.get("floor_gbp"))
                self._send(200, {"html": memo_html(result), "result": result})
            elif self.path == "/api/watch":
                row = watcher.register(req["offer"], req["floor_usd"], req["payday"])
                self._send(200, {"floor_usd": row["floor_usd"], "payday": row["payday"]})
            else:
                self._send(404, {"error": "not found"})
        except Refusal as r:
            self._send(422, {"missing": r.missing, "questions": r.questions})
        except Exception as e:
            self._send(500, {"error": str(e)})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8765"))
    print(f"Salary or Gamble? → http://localhost:{port}")
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()
