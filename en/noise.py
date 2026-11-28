# noise.py: move of the underlying between the last two bars, in bp.
# Used to check that CANDIDATE_MARGIN_BP = 15 exceeds one-minute noise.
import json
from market_tools import get_market_status, FILE

with open(FILE, encoding="utf-8") as f:
    snaps = [json.loads(line) for line in f]

for snap in snaps:
    sid = snap["snapshot_id"]
    bars = snap["underlying"]["last_bars"]
    if len(bars) < 2:
        continue  # not enough bars: skip
    if not get_market_status(sid)["us_market_open"]:
        continue  # market closed: frozen bars, noise is meaningless
    # YOUR TURN: write the move in bp between bars[-1]["close"] and bars[-2]["close"]
    # (formula: absolute value of (last / second-to-last - 1) * 10,000)
    variation_bp = abs(bars[-1]["close"] / bars[-2]["close"] - 1) * 10000
    print(f"{sid:28} {variation_bp:6.1f}")
