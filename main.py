import os, re, time, asyncio
from datetime import datetime, timezone
from typing import Any
import httpx
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

DELTA = "https://api.india.delta.exchange"
BYBIT = "https://api.bybit.com"
app = FastAPI(title="Options Cross Scanner")
app.mount("/static", StaticFiles(directory="static"), name="static")

def num(x):
    try: return float(x)
    except (TypeError, ValueError): return 0.0

def first(d, *keys):
    for k in keys:
        if d.get(k) not in (None, ""): return d[k]
    return None

def parse_delta_symbol(s):
    # Delta option symbols commonly resemble C-BTC-90000-311226 / P-BTC-...
    m = re.match(r"^([CP])-([A-Z0-9]+)-([0-9.]+)-([0-9]{6})$", str(s).upper())
    if not m: return None
    side, asset, strike, expiry = m.groups()
    return asset, float(strike), side, expiry

def parse_bybit_symbol(s):
    # Bybit: BTC-31DEC26-90000-C
    m = re.match(r"^([A-Z0-9]+)-([0-9]{1,2}[A-Z]{3}[0-9]{2})-([0-9.]+)-([CP])$", str(s).upper())
    if not m: return None
    asset, expiry, strike, side = m.groups()
    try:
        dt = datetime.strptime(expiry, "%d%b%y")
        expiry6 = dt.strftime("%d%m%y")
    except ValueError:
        return None
    return asset, float(strike), side, expiry6

async def get_json(client, url, params=None):
    r = await client.get(url, params=params, timeout=15)
    r.raise_for_status()
    return r.json()

@app.get("/")
async def home():
    return FileResponse("static/index.html")

@app.get("/api/health")
async def health():
    return {"ok": True, "time": datetime.now(timezone.utc).isoformat()}

@app.get("/api/scan")
async def scan():
    async with httpx.AsyncClient(headers={"Accept":"application/json","User-Agent":"OptionsCrossScanner/1.0"}) as c:
        tasks = [
            get_json(c, f"{DELTA}/v2/tickers", {"contract_types":"call_options,put_options"}),
            get_json(c, f"{BYBIT}/v5/market/instruments-info", {"category":"option","baseCoin":"BTC","limit":1000}),
            get_json(c, f"{BYBIT}/v5/market/instruments-info", {"category":"option","baseCoin":"ETH","limit":1000}),
            get_json(c, f"{BYBIT}/v5/market/instruments-info", {"category":"option","baseCoin":"XAUT","limit":1000}),
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        delta_raw = results[0] if not isinstance(results[0], Exception) else {}
        bybit_raw = [x for x in results[1:] if not isinstance(x, Exception)]
        errors = []
        for i,x in enumerate(results):
            if isinstance(x, Exception): errors.append(f"{['Delta','Bybit BTC','Bybit ETH','Bybit XAUT'][i]}: {str(x)[:180]}")
        delta_list = delta_raw.get("result", []) if isinstance(delta_raw,dict) else []
        # Bybit instruments can be used to request all option tickers per base coin.
        bases = ["BTC","ETH","XAUT"]
        ticker_tasks = [get_json(c, f"{BYBIT}/v5/market/tickers", {"category":"option","baseCoin":b}) for b in bases]
        ticker_results = await asyncio.gather(*ticker_tasks, return_exceptions=True)
        bybit_map = {}
        bybit_counts = {}
        for i, data in enumerate(ticker_results):
            base = bases[i]
            if isinstance(data, Exception):
                errors.append(f"Bybit {base} tickers: {str(data)[:160]}")
                continue
            items = data.get("result",{}).get("list",[])
            bybit_counts[base] = len(items)
            for t in items:
                p = parse_bybit_symbol(t.get("symbol",""))
                if p: bybit_map[p] = t

        print("DELTA BTC SAMPLES:")
print([d.get("symbol") for d in delta_list
       if "BTC" in str(d.get("symbol"))][:5])

print("BYBIT BTC SAMPLES:")
print([t.get("symbol") for t in bybit_map.values()
       if "BTC" in str(t.get("symbol"))][:5])

print("DELTA COUNTS:", delta_counts)
print("BYBIT COUNTS:", bybit_counts)
        rows = []
        delta_counts = {}
        for d in delta_list:
            sym = d.get("symbol") or d.get("product_symbol") or ""
            p = parse_delta_symbol(sym)
            if not p: continue
            asset, strike, side, expiry = p
            delta_counts[asset] = delta_counts.get(asset,0)+1
            b = bybit_map.get(p)
            if not b: continue
            # Buy Delta ask and sell Bybit bid; reverse direction also evaluated.
            da = num(first(d,"ask","best_ask","ask_price"))
            db = num(first(d,"bid","best_bid","bid_price"))
            ba = num(first(b,"ask1Price","askPrice"))
            bb = num(first(b,"bid1Price","bidPrice"))
            # Delta ticker response may nest quotes in quotes object.
            q = d.get("quotes") or {}
            if not da: da=num(first(q,"ask","best_ask","ask_price"))
            if not db: db=num(first(q,"bid","best_bid","bid_price"))
            if not ba and not bb: continue
            if da>0 and bb>0:
                rows.append({"asset":asset,"expiry":expiry,"strike":strike,"type":"Call" if side=="C" else "Put",
                    "delta_symbol":sym,"bybit_symbol":b.get("symbol"),"delta_bid":db,"delta_ask":da,
                    "bybit_bid":bb,"bybit_ask":ba,"buy_on":"Delta" if bb-da>0 else "Bybit",
                    "gross_edge":round(max(bb-da, db-ba),8),
                    "direction":"Buy Delta / Sell Bybit" if bb-da>=db-ba else "Buy Bybit / Sell Delta"})
        rows.sort(key=lambda x:x["gross_edge"], reverse=True)
        return {"updated":datetime.now(timezone.utc).isoformat(),"rows":rows[:500],
                "counts":{"delta":len(delta_list),"bybit":bybit_counts,"matched":len(rows)},
                "errors":errors,
                "note":"Indicative public market data only. Fees, size/depth, contract multipliers, settlement and FX are not included. Verify symbol matching before trading."}
