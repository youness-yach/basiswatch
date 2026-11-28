# qref.py: what share of the books absorbs each size?
import json
from calc import avg_price_for_size, spread_bp

with open("data/snapshots.jsonl", encoding="utf-8") as f:
    snapshots = [json.loads(l) for l in f]

for snap in snapshots:
    asks, bids = snap["token"]["asks"], snap["token"]["bids"]
    line = [snap["run_id"], snap["ticker"]]
    for q in (100, 500, 1000, 5000, 10000):  # your turn: add 500, 5000, 10000
        a = avg_price_for_size(asks, q)
        b = avg_price_for_size(bids, q)
        c = spread_bp(a, b)
        line.append((q, a, b, c))  # executable on both sides?
    print(line)
