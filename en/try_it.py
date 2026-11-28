# try_it.py: plug YOUR functions into a real snapshot (throwaway, not part of the project)
import json
from calc import avg_price_for_size, gross_gap_bp, net_gap_bp

with open("data/snapshots.jsonl", encoding="utf-8") as f:
    snapshots = [
        json.loads(line) for line in f
    ]  # one JSON line = one Python dictionary

snap = snapshots[4]  # line 1 = index 0: AAPL, first pass
asks = snap["token"]["asks"]  # list of levels [price, volume, ts]
bids = snap["token"]["bids"]
bars = snap["underlying"]["last_bars"]
if not bars:  # snapshot without underlying (lines 6, 11 to 15): no calculation
    print("missing data")
    raise SystemExit
ref = bars[-1]["close"]  # last close of the underlying: 344.87

q = 1000  # reference size in dollars
ask_price = avg_price_for_size(asks, q)
bid_price = avg_price_for_size(bids, q)
net_side_buy = net_gap_bp("token_cheap", ask_price, ref, 10)
net_side_sell = net_gap_bp("token_rich", bid_price, ref, 10)
token_price = (ask_price + bid_price) / 2  # your decision: mid of the average prices
print(ask_price, bid_price, token_price)
print(net_side_buy, net_side_sell)
print(gross_gap_bp(token_price, ref))

# for each snapshot WITH an underlying: gross from the mid, then net for both sides at 10 and 80 bp
for snap in snapshots:
    bars = snap["underlying"]["last_bars"]
    if not bars:
        continue  # missing data: skip
    underlying = bars[-1]["close"]
    ask_price = avg_price_for_size(snap["token"]["asks"], 1000)
    bid_price = avg_price_for_size(snap["token"]["bids"], 1000)
    if ask_price is None or bid_price is None:
        continue
    for fees in (10, 80):
        net_rich = net_gap_bp("token_rich", bid_price, underlying, fees)
        net_cheap = net_gap_bp("token_cheap", ask_price, underlying, fees)
        print(
            snap["run_id"], snap["ticker"], fees, round(net_rich, 1), round(net_cheap, 1)
        )
