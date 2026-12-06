"""Haalt dagelijks marktdata op en slaat die op als CSV in de map data/.

- Koersen (aandelen, ETF's, crypto, valuta, macro) via yfinance (Yahoo Finance).
- On-chain BTC-data via de gratis BGeometrics-API (bitcoin-data.com):
  max 10 verzoeken per uur en 15 per dag, waarden ongeveer 7 dagen vertraagd.

Bevat geen persoonlijke gegevens (geen posities of bedragen).
"""
import datetime as dt
import json
import os
import pathlib
import time

import pandas as pd
import requests
import yfinance as yf

ROOT = pathlib.Path(__file__).resolve().parent
DATA = ROOT / "data"
PRICES = DATA / "prices"
ONCHAIN = DATA / "onchain"
for p in (PRICES, ONCHAIN):
    p.mkdir(parents=True, exist_ok=True)

# Dagelijks: 8 verzoeken (binnen het gratis maximum van 15 per dag).
ONCHAIN_DAILY = [
    "realized-price", "mvrv", "mvrv-zscore", "puell-multiple",
    "realized-cap", "market-cap", "supply-current", "thermo-cap",
]
# Eenmalige historie (alleen bij BACKFILL=true): 3 extra verzoeken, max 4 jaar.
ONCHAIN_BACKFILL = ["realized-price", "mvrv", "puell-multiple"]

NOW = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
status = {"run_utc": NOW, "prices_ok": [], "prices_failed": {}, "onchain_ok": [], "onchain_failed": {}}


def read_tickers():
    out = []
    for line in (ROOT / "tickers.txt").read_text(encoding="utf-8").splitlines():
        sym = line.split("#", 1)[0].strip()
        if sym:
            out.append(sym)
    return out


def safe(sym):
    return sym.replace("^", "IDX_").replace("=", "_").replace("/", "_")


def fetch_prices():
    latest = []
    for sym in read_tickers():
        f = PRICES / f"{safe(sym)}.csv"
        try:
            old = pd.read_csv(f, parse_dates=["Date"]) if f.exists() else None
            t = yf.Ticker(sym)
            if old is not None and len(old):
                start = (old["Date"].max() - pd.Timedelta(days=10)).strftime("%Y-%m-%d")
                new = t.history(start=start, auto_adjust=False)
            else:
                new = t.history(period="max", auto_adjust=False)
            if new is None or new.empty:
                raise ValueError("geen data ontvangen")
            new = new.reset_index()
            new["Date"] = pd.to_datetime(new["Date"]).dt.tz_localize(None).dt.normalize()
            cols = [c for c in ["Date", "Open", "High", "Low", "Close", "Adj Close", "Volume"] if c in new.columns]
            new = new[cols]
            df = pd.concat([old, new]) if old is not None else new
            df = df.drop_duplicates("Date", keep="last").sort_values("Date")
            df.to_csv(f, index=False, date_format="%Y-%m-%d")
            last, prev = df.iloc[-1], (df.iloc[-2] if len(df) > 1 else df.iloc[-1])
            latest.append({
                "ticker": sym,
                "date": last["Date"].strftime("%Y-%m-%d"),
                "close": round(float(last["Close"]), 4),
                "prev_close": round(float(prev["Close"]), 4),
                "change_pct": round((float(last["Close"]) / float(prev["Close"]) - 1) * 100, 2),
                "fetched_utc": NOW,
            })
            status["prices_ok"].append(sym)
        except Exception as e:  # één ticker mag falen zonder de rest te stoppen
            status["prices_failed"][sym] = str(e)[:200]
        time.sleep(1)
    if latest:
        pd.DataFrame(latest).to_csv(DATA / "latest.csv", index=False)


def _rows(payload):
    rows = payload if isinstance(payload, list) else [payload]
    return [{k: v for k, v in r.items() if k != "message"} for r in rows if isinstance(r, dict) and "d" in r]


def fetch_onchain(metric, full=False):
    url = f"https://bitcoin-data.com/v1/{metric}" + ("" if full else "/last")
    try:
        r = requests.get(url, timeout=60)
        r.raise_for_status()
        rows = _rows(r.json())
        if not rows:
            raise ValueError(f"onverwacht antwoord: {r.text[:150]}")
        f = ONCHAIN / f"{metric}.csv"
        new = pd.DataFrame(rows)
        df = pd.concat([pd.read_csv(f), new]) if f.exists() else new
        df = df.drop_duplicates("d", keep="last").sort_values("d")
        df.to_csv(f, index=False)
        status["onchain_ok"].append(metric + (" (historie)" if full else ""))
    except Exception as e:
        status["onchain_failed"][metric] = str(e)[:200]
    time.sleep(3)


def main():
    fetch_prices()
    if os.environ.get("BACKFILL", "false").lower() == "true":
        for m in ONCHAIN_BACKFILL:
            fetch_onchain(m, full=True)
    for m in ONCHAIN_DAILY:
        fetch_onchain(m)
    (DATA / "status.json").write_text(json.dumps(status, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(status, indent=2, ensure_ascii=False))
    if not status["prices_ok"] and not status["onchain_ok"]:
        raise SystemExit("Alles mislukt; zie status hierboven.")


if __name__ == "__main__":
    main()
