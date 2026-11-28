# collect.py · B1.3: one pass = one snapshot per ticker, appended to data/snapshots.jsonl
# JSONL = one JSON line per record. Mode "a" (append): we never erase or rewrite
# a line already written, which makes the file usable as an audit trail (A6).

import json
import time
from datetime import datetime, timezone

import warnings

warnings.filterwarnings(
    "ignore", message=".*inplace.*"
)  # yfinance internal deprecations, no effect on the data

import requests
import yfinance as yf

KRAKEN = "https://api.kraken.com/0/public"
ASSET_CLASS = "tokenized_asset"
FILE = "data/snapshots.jsonl"
N_LEVELS = (
    25  # levels requested per side: enough to walk realistic sizes (B1.4)
)

# Configuration (not collected data): underlying ticker -> Kraken pair.
TRACKED = {
    "AAPL": "AAPLx/USD",
    "NVDA": "NVDAx/USD",
    "TSLA": "TSLAx/USD",
    "SPY": "SPYx/USD",
    "MSFT": "MSFTx/USD",  # control instrument: 24/5, hence post_only at the weekend
}

run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")  # pass identifier
print("pass:", run_id)

# 0. yfinance warm-up: the first calls of a process fail (diag_yf.py, 22/11).
#    At most 8 attempts, BEFORE the Kraken books, so that book and bars stay close in time.
warm_up = False
for attempt in range(8):
    if len(yf.Ticker("SPY").history(period="5d", interval="1m", prepost=True)) > 0:
        warm_up = True
        break
    time.sleep(5)
print(
    "yfinance warm-up:",
    "ok" if warm_up else "failure",
    "after",
    attempt + 1,
    "attempt(s)",
)

# ---------- Pair metadata: a single call per pass ----------
pairs = {}
pairs_error = None
try:
    r = requests.get(f"{KRAKEN}/AssetPairs", params={"aclass_base": ASSET_CLASS}, timeout=10)
    r.raise_for_status()
    response = r.json()
    if response["error"]:
        pairs_error = str(response["error"])
    else:
        pairs = response["result"]
except Exception as e:  # a failure must not stop the pass (A3)
    pairs_error = str(e)

# ---------- One snapshot per ticker ----------
for ticker, pair in TRACKED.items():
    errs = []
    if pairs_error:
        errs.append({"step": "asset_pairs", "message": pairs_error})

    # 1. Pair status and parameters, read from what we already downloaded.
    meta = None
    for info in pairs.values():
        if info.get("wsname") == pair:
            meta = {
                "pair_status": info.get("status"),
                "tick_size": info.get("tick_size"),
                "ordermin": info.get("ordermin"),
                "costmin": info.get("costmin"),
            }
            break

    # 2. Token book: RAW levels, call time recorded just before.
    asks, bids, depth_at = [], [], datetime.now(timezone.utc).isoformat()
    time.sleep(1)  # ~1 call per second on the public API
    try:
        r = requests.get(
            f"{KRAKEN}/Depth",
            params={"pair": pair, "count": N_LEVELS, "asset_class": ASSET_CLASS},
            timeout=10,
        )
        r.raise_for_status()
        d = r.json()
        if d["error"]:
            errs.append({"step": "depth", "message": str(d["error"])})
        else:
            book = d["result"][list(d["result"].keys())[0]]
            asks, bids = book["asks"], book["bids"]
    except Exception as e:
        errs.append({"step": "depth", "message": str(e)})

        # 3. Underlying: at most 2 attempts (never an endless loop, A3), we record how many were needed.
    bars, attempts = None, 0
    yf_at = datetime.now(timezone.utc).isoformat()
    for attempt in range(2):
        attempts += 1
        try:
            bars = yf.Ticker(ticker).history(period="5d", interval="1m", prepost=True)
            if not bars.empty:
                break  # success: stop retrying
        except Exception as e:
            errs.append({"step": "underlying", "message": str(e)})
        time.sleep(3)  # short wait before the 2nd attempt

    recent_bars, last_with_volume = [], None
    if bars is None or bars.empty:
        errs.append(
            {
                "step": "underlying",
                "message": f"no bar after {attempts} attempts",
            }
        )
    else:
        for bar_time, line in bars.tail(5).iterrows():
            recent_bars.append(
                {
                    "time_utc": bar_time.tz_convert("UTC").isoformat(),
                    "close": float(line["Close"]),
                    "volume": int(line["Volume"]),
                }
            )
        swapped = bars[bars["Volume"] > 0]
        if len(swapped) > 0:
            last_with_volume = swapped.index[-1].tz_convert("UTC").isoformat()

    # 4. The snapshot: observations only, nothing computed.
    snapshot = {
        "schema_version": 1,
        "run_id": run_id,
        "snapshot_id": f"{run_id}_{ticker}",
        "ticker": ticker,
        "token_pair": pair,
        "collected_at_utc": run_id,
        "token": {
            "meta": meta,
            "depth_call_at_utc": depth_at,
            "asks": asks,
            "bids": bids,
        },
        "underlying": {
            "source": "yfinance",
            "source_version": yf.__version__,
            "params": {"period": "5d", "interval": "1m", "prepost": True},
            "call_at_utc": yf_at,
            "last_bars": recent_bars,
            "last_bar_with_volume_utc": last_with_volume,
            "attempts": attempts,
        },
        "errors": errs,
    }
    with open(FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(snapshot) + "\n")  # one line = one snapshot
    print(ticker, "| levels:", len(asks), len(bids), "| errors:", len(errs))
