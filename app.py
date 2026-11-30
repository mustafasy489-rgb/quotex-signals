from flask import Flask, render_template_string
import urllib.request
import json
import calendar
from datetime import datetime
import threading
import time

app = Flask(__name__)

SYMBOLS = {
    "EUR/USD": "EURUSD=X",
    "GBP/USD": "GBPUSD=X",
    "USD/JPY": "USDJPY=X",
    "XAU/USD": "GC=F",
    "EUR/GBP": "EURGBP=X",
    "AUD/USD": "AUDUSD=X",
    "USD/CAD": "USDCAD=X",
    "BTC/USD": "BTC-USD",
}

signals_data = []

def now_turkey():
    utc = datetime.utcnow()
    ts = calendar.timegm(utc.timetuple()) + 3 * 3600
    return datetime.utcfromtimestamp(ts)

def get_price(symbol):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?interval=1m&range=1d"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    data = json.loads(urllib.request.urlopen(req, timeout=15).read())
    q = data["chart"]["result"][0]["indicators"]["quote"][0]
    c = [x for x in q["close"] if x is not None]
    h = [x for x in q["high"] if x is not None]
    l = [x for x in q["low"] if x is not None]
    return c, h, l

def calc_rsi(c, p=14):
    g, l = [], []
    for i in range(1, len(c)):
        d = c[i] - c[i-1]
        g.append(max(d, 0))
        l.append(max(-d, 0))
    ag = sum(g[-p:]) / p
    al = sum(l[-p:]) / p
    return 100 if al == 0 else round(100 - (100 / (1 + ag / al)), 1)

def calc_ema(c, p):
    k = 2 / (p + 1)
    e = c[0]
    for x in c[1:]:
        e = x * k + e * (1 - k)
    return round(e, 5)

def calc_stoch(c, h, l, p=14):
    lo = min(l[-p:])
    hi = max(h[-p:])
    return 50 if hi == lo else round((c[-1] - lo) / (hi - lo) * 100, 1)

def calc_bb(c, p=20):
    if len(c) < p:
        return None, None
    r = c[-p:]
    avg = sum(r) / p
    std = (sum((x - avg) ** 2 for x in r) / p) ** 0.5
    return round(avg - 2 * std, 5), round(avg + 2 * std, 5)

def analyze_all():
    global signals_data
    results = []
    for name, symbol in SYMBOLS.items():
        try:
            c, h, l = get_price(symbol)
            price = round(c[-1], 5)
            rsi = calc_rsi(c)
            stoch = calc_stoch(c, h, l)
            ema9 = calc_ema(c, 9)
            ema21 = calc_ema(c, 21)
            macd = round(calc_ema(c, 12) - calc_ema(c, 26), 6)
            bbl, bbh = calc_bb(c)
            trend = "📈 صاعد" if ema9 > ema21 else "📉 هابط"
            s = 0
            if rsi < 30: s += 2
            elif rsi < 45: s += 1
            elif rsi > 70: s -= 2
            elif rsi > 55: s -= 1
            if macd > 0: s += 1
            else: s -= 1
            if stoch < 20: s += 2
            elif stoch > 80: s -= 2
            if bbl and price <= bbl: s += 2
            if bbh and price >= bbh: s -= 2
            if len(c) >= 3:
                if c[-1] > c[-2] > c[-3]: s += 1
                elif c[-1] < c[-2] < c[-3]: s -= 1
            if s >= 2: action = "⬆️ CALL"; color = "green"
            elif s <= -2: action = "⬇️ PUT"; color = "red"
            else: action = "⏳ انتظار"; color = "orange"
            results.append({
                "name": name, "price": price,
                "rsi": rsi, "stoch": stoch,
                "trend": trend, "score": s,
                "action": action, "color": color,
                "time": now_turkey().strftime("%H:%M:%S"),
                "error": None
            })
        except Exception as e:
            results.append({"name": name, "error": str(e), "color": "orange"})
    signals_data = results

def background_loop():
    while True:
        try:
            analyze_all()
        except:
            pass
        time.sleep(120)

threading.Thread(target=background_loop, daemon=True).start()

HTML = """
<!DOCTYPE html>
<html dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Quotex Signals</title>
<meta http-equiv="refresh" content="120">
<style>
body{font-family:Arial;background:#0d1117;color:#fff;padding:10px;margin:0}
h1{color:#58a6ff;text-align:center;font-size:1.4em;margin:10px 0}
.card{background:#161b22;border-radius:10px;padding:12px;margin:8px 0;border-right:5px solid}
.green{border-color:#2ea043;background:#0d1f0d}
.red{border-color:#f85149;background:#1f0d0d}
.orange{border-color:#d29922}
.pair{font-size:1.1em;font-weight:bold}
.action{font-size:1.3em;font-weight:bold;margin:4px 0}
.info{color:#8b949e;font-size:0.85em;margin:2px 0}
.center{text-align:center;color:#8b949e;margin:8px 0;font-size:0.85em}
.badge{display:inline-block;padding:2px 8px;border-radius:10px;font-size:0.8em;margin-right:5px}
.b-green{background:#2ea043;color:#fff}
.b-red{background:#f85149;color:#fff}
.b-orange{background:#d29922;color:#fff}
</style>
</head>
<body>
<h1>📊 Quotex Signals</h1>
<div class="center">🕐 {{ update_time }} (تركيا) | يتحدث كل دقيقتين</div>
{% for s in signals %}
<div class="card {{ s.color }}">
{% if s.error %}
  <div class="pair">❌ {{ s.name }}</div>
  <div class="info">{{ s.error }}</div>
{% else %}
  <div class="pair">
    🪙 {{ s.name }}
    <span class="badge b-{{ s.color }}">{{ s.action }}</span>
  </div>
  <div class="action" style="color:{% if s.color=='green' %}#2ea043{% elif s.color=='red' %}#f85149{% else %}#d29922{% endif %}">
    {{ s.action }}
  </div>
  <div class="info">🎯 النقاط: <b>{{ s.score }}</b> | {{ s.trend }}</div>
  <div class="info">💰 {{ s.price }} | RSI: {{ s.rsi }} | Stoch: {{ s.stoch }}</div>
  <div class="info">🕐 {{ s.time }}</div>
{% endif %}
</div>
{% endfor %}
<div class="center">⚠️ حساب تجريبي فقط</div>
</body>
</html>
"""

@app.route("/")
def index():
    t = now_turkey().strftime("%H:%M:%S")
    return render_template_string(HTML, signals=signals_data, update_time=t)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
