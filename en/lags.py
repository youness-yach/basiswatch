# lags.py: measures the actual lags in data/snapshots.jsonl to set the thresholds (A4/A6).
# Read only. Run: python lags.py
import json
from market_tools import get_market_status, get_underlying_quote, get_token_book, FILE

with open(FILE, encoding="utf-8") as f:
    snaps = [json.loads(line) for line in f]

print(f"{'snapshot_id':28} {'session':13} {'bar_age_min':>13} {'book_age':>13}")
for snap in snaps:
    sid = snap["snapshot_id"]
    session = get_market_status(sid)["session"]
    age = get_underlying_quote(sid).get(
        "bar_age_min"
    )  # .get: None if status "absent"
    age_txt = "-" if age is None else f"{age:.1f}"
    book_age = get_token_book(sid, 1000)["max_update_age_s"]
    print(f"{sid:28} {session:13} {age_txt:>13} {book_age:>13}")
