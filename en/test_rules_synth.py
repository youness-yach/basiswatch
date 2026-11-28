# test_rules_synth.py: the rules in code must recover the 10 built labels. No API call.
import csv

from rules import rules_only

with open("data/labels_synth.csv", encoding="utf-8", newline="") as f:
    case = list(csv.DictReader(f))

ok = 0
for c in case:
    r = rules_only(c["snapshot_id"])
    cheap = r["label"] == c["label"]
    ok += cheap  # True counts as 1
    print(
        c["snapshot_id"],
        "| expected:",
        c["label"],
        "| rules :",
        r["label"],
        "| OK" if cheap else "| MISMATCH",
    )
print(f"{ok}/{len(case)}")
