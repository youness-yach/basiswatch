# test_rules.py: compares the rules in code with the labels already obtained with the agent. No API call.
from rules import rules_only

EXPECTED = {
    "20261122T162912Z_AAPL": "MARKET_CLOSED",  # weekend
    "20261123T193513Z_MSFT": "NO_GAP",  # regular session
    "20261123T193513Z_AAPL": "NO_GAP",
    "20261123T193513Z_NVDA": "NO_GAP",
    "20261123T193513Z_TSLA": "NO_GAP",
}

for sid, expected in EXPECTED.items():
    r = rules_only(sid)
    print(sid, r, "OK" if r["label"] == expected else f"MISMATCH (expected {expected})")
