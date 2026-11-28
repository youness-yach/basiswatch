# count_q.py: for each size Q, how many books (excluding MSFT) have a round trip <= 10 bp?
import json
from calc import avg_price_for_size, spread_bp

THRESHOLD_BP = 10  # set BEFORE looking (decision rule, A6)
with open("data/snapshots.jsonl", encoding="utf-8") as f:
    snapshots = [json.loads(line) for line in f]

for q in (100, 500, 1000, 5000, 10000):
    ok, total = 0, 0
    for snap in snapshots:
        if snap["ticker"] == "MSFT":  # post_only book at the weekend: separate case
            continue
        a = avg_price_for_size(snap["token"]["asks"], q)
        b = avg_price_for_size(snap["token"]["bids"], q)
        if a is None or b is None:
            continue  # size not absorbed (within the 25 levels): not counted
        total += 1
        if spread_bp(a, b) <= THRESHOLD_BP:
            ok += 1
        elif q == 1000:
            print(
                "  failure at $1000:",
                snap["ticker"],
                snap["run_id"],
                round(spread_bp(a, b), 1),
            )
    print(q, ok, "/", total)
