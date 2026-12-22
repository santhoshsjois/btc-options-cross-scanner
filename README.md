# Options Cross Scanner (read-only starter)

## What it does
- Website dashboard comparing Delta Exchange India option tickers with Bybit option tickers.
- BTC, ETH, XAUT discovery/query attempt; an asset appears only if both venues expose compatible instruments.
- Shows top-of-book bid/ask, matched rows, gross price edge and refresh controls.
- No API keys, account access, or order placement.

## Run locally
Python 3.10+
```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
uvicorn main:app --reload
```
Open http://127.0.0.1:8000

## Deploy as a website
1. Push this folder to a private or public GitHub repository.
2. Create a new Web Service on Render (or another Python ASGI host) and connect the repository.
3. Build command: `pip install -r requirements.txt`
4. Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
5. Open the deployed URL.

## Important limitations
- This is a starter implementation, not a validated trading system.
- Exchange APIs can change, rate-limit, block hosting regions, or return incomplete data.
- Symbol parsing and matching must be validated against current live API responses before any use.
- The current matching key assumes Delta `C/P-ASSET-STRIKE-DDMMYY` and Bybit `ASSET-DDMMMYY-STRIKE-C/P` formats. Any unmatched format is skipped.
- Gross edge compares displayed premium quote numbers only. It does NOT normalize contract multipliers, quote currencies, settlement conventions, tick sizes, fees, depth/size, latency, or FX. Do not interpret it as profit or executable arbitrage.
- Delta API product availability is region/account dependent. Bybit availability and access may be restricted in some jurisdictions.
- XAUT will show only if both exchanges list matching options; otherwise it will have no rows.
- This app never places trades. Do not add trading keys to this project.
