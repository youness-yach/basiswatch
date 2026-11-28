# init_labels.py: creates or completes data/labels.csv (one line per snapshot) and prints the labelling status.
# It NEVER OVERWRITES your labels: it only adds the missing snapshots. Rerun it after each new collection.
# Before running it: save and close labels.csv in the editor (otherwise your unsaved changes would be lost).
import csv
import json
import os
from collections import Counter

FILE = "data/labels.csv"
# The 7 labels you can assign by hand. CORPORATE_EVENT is excluded: events are not collected.
VALID_LABELS = {
    "UNCLASSIFIABLE",
    "MARKET_CLOSED",
    "STALE_DATA",
    "LIQUIDITY",
    "NO_GAP",
    "FEES",
    "CANDIDATE",
}

# 1) all the identifiers present in the snapshots
ids = [
    json.loads(l)["snapshot_id"]
    for l in open("data/snapshots.jsonl", encoding="utf-8")
    if l.strip()
]

# 2) the lines already in the CSV (with your labels)
lines = []
if os.path.exists(FILE):
    with open(FILE, encoding="utf-8", newline="") as f:
        lines = list(csv.DictReader(f))
already = {l["snapshot_id"] for l in lines}

# 3) we append at the end of the file the snapshots not yet in it, with an empty label
for sid in ids:
    if sid not in already:
        lines.append({"snapshot_id": sid, "label": "", "note": ""})
        already.add(sid)

with open(FILE, "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["snapshot_id", "label", "note"])
    w.writeheader()
    w.writerows(lines)

# 4) report: to complete, spelling mistakes, breakdown by label
empties = [l["snapshot_id"] for l in lines if not l["label"].strip()]
invalids = [
    (l["snapshot_id"], l["label"])
    for l in lines
    if l["label"].strip() and l["label"].strip() not in VALID_LABELS
]
print(
    f"{len(lines)} snapshots | {len(lines) - len(empties)} labelled | {len(empties)} to do"
)
for sid, e in invalids:
    print("INVALID LABEL:", sid, "->", repr(e))
print(
    "breakdown:",
    dict(
        Counter(
            l["label"].strip() for l in lines if l["label"].strip() in VALID_LABELS
        )
    ),
)
