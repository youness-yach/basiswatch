# try_batch.py: runs the agent on several snapshots and summarises. Expected total cost: < $0.01
import json
from agent import run_agent

IDS = ["20261123T193513Z_TSLA"] * 5  # same snapshot, 5 times: chance or specific to TSLA?

for sid in IDS:
    r = run_agent(sid)
    label = r["parsed"]["label"] if r["parsed"] else None
    print(label, r["valid_first_try"], r["stop"])  # counted, not fatal
    print(
        sid,
        r["stop"],
        "iterations:",
        len(r["trace"]),
        "tokens:",
        r["tokens"],
        "cout:",
        r["cost_usd"],
    )
