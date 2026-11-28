# explore.py · B1.2: look at the RAW responses before writing anything else.
# Read only, public data, no API key, no account, no execution.

import json
import time
from datetime import datetime, timezone

import requests
import yfinance as yf

KRAKEN = (
    "https://api.kraken.com/0/public"  # public endpoints: no authentication
)
ASSET_CLASS = "tokenized_asset"  # without this parameter, Kraken looks for crypto pairs and does not find AAPLx
COUNT = 10  # levels requested per side of the book; try 100 next

# ---------- 1. Which tokenised pairs exist? ----------
# We do not guess pair names: we ask Kraken for them.
r = requests.get(f"{KRAKEN}/AssetPairs", params={"aclass_base": ASSET_CLASS}, timeout=10)
r.raise_for_status()  # raises an error if the server answers 4xx or 5xx
response = r.json()
print(
    "errors:", response["error"]
)  # Kraken puts its errors here, even with an HTTP 200
pairs = response["result"]
print("number of tokenised pairs:", len(pairs))

# One complete entry, to see the structure and the field names.
first_key = list(pairs.keys())[0]
print("example:", first_key)
print(json.dumps(pairs[first_key], indent=2)[:1200])

# The pairs we care about: AAPL here; add NVDA, TSLA, MSFT, SPY next.
for key, info in pairs.items():
    if "AAPL" in key or "AAPL" in str(info.get("altname", "")):
        print(
            "AAPL ->",
            key,
            "| altname:",
            info.get("altname"),
            "| wsname:",
            info.get("wsname"),
        )

# ---------- 2. Token ticker and book ----------
PAIR = "AAPLx/USD"  # FIX IT based on what section 1 just printed

time.sleep(1)  # about one call per second: courtesy towards the public API
t = requests.get(
    f"{KRAKEN}/Ticker", params={"pair": PAIR, "asset_class": ASSET_CLASS}, timeout=10
).json()
print("Ticker, errors:", t["error"])
print(json.dumps(t["result"], indent=2)[:1500])  # a = ask, b = bid, c = last trade

time.sleep(1)
d = requests.get(
    f"{KRAKEN}/Depth",
    params={"pair": PAIR, "count": COUNT, "asset_class": ASSET_CLASS},
    timeout=10,
).json()
print("Depth, errors:", d["error"])

# The book is stored under a key that is not necessarily the requested name:
# we READ the key instead of assuming it (A5: we do not trust an assumption).
book_key = list(d["result"].keys())[0]
book = d["result"][book_key]
print("book key:", book_key)
print(
    "best ask:", book["asks"][0]
)  # [price, volume, timestamp]; strings for price and volume
print("best bid:", book["bids"][0])
print("asks ascending?", float(book["asks"][0][0]) <= float(book["asks"][-1][0]))
print(
    "bids descending?", float(book["bids"][0][0]) >= float(book["bids"][-1][0])
)

# Size estimate (NOT a measurement): see "tokens" above.
text = json.dumps(d["result"])
print("characters:", len(text), "| estimated tokens ≈", round(len(text) / 3.5))

# Number of levels actually received on each side (do not guess: count).
print("asks levels:", len(book["asks"]), "| bids levels:", len(book["bids"]))

for price, volume, ts in book["asks"]:
    # Level value in dollars = price × volume. ts = Unix time in seconds (UTC).
    print(
        "ASK",
        price,
        volume,
        "≈",
        round(float(price) * float(volume), 2),
        "$",
        datetime.fromtimestamp(ts, timezone.utc).strftime("%H:%M:%S"),
        "UTC",
    )

print("bids levels:", len(book["bids"]), "| asks levels:", len(book["asks"]))

for price, volume, ts in book["bids"]:
    # Level value in dollars = price × volume. ts = Unix time in seconds (UTC).
    print(
        "BID",
        price,
        volume,
        "≈",
        round(float(price) * float(volume), 2),
        "$",
        datetime.fromtimestamp(ts, timezone.utc).strftime("%H:%M:%S"),
        "UTC",
    )


# ---------- 3. The underlying (US market) ----------
# We take 1-minute bars, including pre-market and after-hours: this way every
# price comes WITH its time, which lets us judge whether it is stale (STALE_DATA).
bars = yf.Ticker("AAPL").history(period="5d", interval="1m", prepost=True)
print(bars.tail(3))  # index = time (US time zone)
last = bars.iloc[-1]
print("last price:", last["Close"], "| bar from:", bars.index[-1])
age = datetime.now(timezone.utc) - bars.index[-1].to_pydatetime()
print("age of the last bar:", age)

# The status of your five pairs
for key, info in pairs.items():
    if info.get("wsname") in (
        "AAPLx/USD",
        "NVDAx/USD",
        "TSLAx/USD",
        "SPYx/USD",
        "MSFTx/USD",
    ):
        print(info["wsname"], "| status :", info.get("status"), "| key:", key)
