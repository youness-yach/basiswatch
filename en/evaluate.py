# evaluate.py: runs the agent AND the rules in code on all labelled snapshots, then computes the metrics.
# Usage:  python evaluate.py base            -> runs (resumes where it stopped) then prints the report
#         python evaluate.py base --report   -> only prints the report (no API call)
# Each run is identified by a name (e.g. "base", "effort_low", "sonnet"): data/eval_<name>.jsonl, one line per snapshot.
import csv
import json
import os
import sys
import time
from collections import defaultdict

from agent import run_agent
from rules import rules_only
from config import MODEL, EFFORT

DATASETS = {"real": "data/labels.csv", "synth": "data/labels_synth.csv"}

# THRESHOLDS SET ON 24 NOVEMBER 2026, BEFORE ANY MEASUREMENT. Do not change after seeing the results.
ACCURACY_THRESHOLD = 0.90  # agent accuracy, at least
INVALID_THRESHOLD = 0.05  # share of invalid_json, at most
REPETITION_THRESHOLD = 0.05  # share of repetition, at most
COST_THRESHOLD = 0.002  # average cost per snapshot in dollars, at most


def read_labels(filepath):
    if not os.path.exists(filepath):
        return []
    with open(filepath, encoding="utf-8", newline="") as f:
        return [
            l for l in csv.DictReader(f) if l["label"].strip()
        ]  # lines without a label are ignored


def run_file(name):
    return f"data/eval_{name}.jsonl"


def launch(name):
    filepath = run_file(name)
    facts = set()  # snapshots already evaluated in this run: we do not pay for them again
    if os.path.exists(filepath):
        facts = {
            json.loads(l)["snapshot_id"]
            for l in open(filepath, encoding="utf-8")
            if l.strip()
        }
    with open(
        filepath, "a", encoding="utf-8"
    ) as f:  # "a": we append, a stop midway loses nothing
        for dataset, file in DATASETS.items():
            for line in read_labels(file):
                sid = line["snapshot_id"]
                if sid in facts:
                    continue
                begin = (
                    time.perf_counter()
                )  # stopwatch: latency is one of the report's metrics
                r = run_agent(sid)
                duration = time.perf_counter() - begin
                parsed = r["parsed"]
                result = {
                    "run": name,
                    "model": MODEL,
                    "dataset": dataset,
                    "snapshot_id": sid,
                    "expected": line["label"].strip(),
                    "agent": parsed["label"] if parsed else None,
                    "escalate": parsed["escalate"] if parsed else None,
                    "rules": rules_only(sid)["label"],
                    "stop": r["stop"],
                    "valid_first_try": r["valid_first_try"],
                    "cost_usd": r["cost_usd"],
                    "tokens": r["tokens"],
                    "effort": EFFORT,
                    "duration_s": round(duration, 1),
                }
                f.write(json.dumps(result, ensure_ascii=False) + "\n")
                f.flush()  # written to disk immediately
                print(
                    dataset,
                    sid,
                    "expected",
                    result["expected"],
                    "| agent",
                    result["agent"],
                    "| rules",
                    result["rules"],
                    "|",
                    r["stop"],
                )


def part(n, total):
    return f"{n}/{total} = {100 * n / total:.1f} %" if total else "n/a"


def report(name):
    lines = [
        json.loads(l) for l in open(run_file(name), encoding="utf-8") if l.strip()
    ]
    for dataset in DATASETS:
        L = [x for x in lines if x["dataset"] == dataset]
        if not L:
            continue
        n = len(L)
        ok_agent = sum(x["agent"] == x["expected"] for x in L)
        ok_rules = sum(x["rules"] == x["expected"] for x in L)
        invalid = sum(x["stop"] == "invalid_json" for x in L)
        repeats = sum(x["stop"] == "repetition" for x in L)
        others = [
            x["stop"]
            for x in L
            if x["stop"] not in ("final", "invalid_json", "repetition")
        ]
        repaired = sum(x["valid_first_try"] is False for x in L)
        escalations = sum(bool(x["escalate"]) for x in L)
        cost = sum(x["cost_usd"] for x in L)
        durations = [
            x["duration_s"] for x in L if "duration_s" in x
        ]  # the old runs (base, base2) have no duration
        if durations:
            print(f"average duration  : {sum(durations) / len(durations):.1f} s per snapshot")
        print(f"\n=== {name} | dataset {dataset} | {n} snapshots | model {L[0]['model']} ===")
        print(
            "agent accuracy    :",
            part(ok_agent, n),
            "(threshold",
            f"{ACCURACY_THRESHOLD:.0%})",
            "OK" if ok_agent / n >= ACCURACY_THRESHOLD else "BELOW THRESHOLD",
        )
        print("rules accuracy    :", part(ok_rules, n))
        print(
            "invalid json      :",
            part(invalid, n),
            "(threshold",
            f"{INVALID_THRESHOLD:.0%})",
            "OK" if invalid / n <= INVALID_THRESHOLD else "ABOVE",
        )
        print(
            "repetition        :",
            part(repeats, n),
            "(threshold",
            f"{REPETITION_THRESHOLD:.0%})",
            "OK" if repeats / n <= REPETITION_THRESHOLD else "ABOVE",
        )
        print(
            "other stops       :",
            others if others else "none",
            "| repairs needed :",
            repaired,
        )
        print("escalate          :", part(escalations, n))
        print(
            f"average cost      : {cost / n:.6f} $ (threshold {COST_THRESHOLD} $)",
            "OK" if cost / n <= COST_THRESHOLD else "ABOVE",
            f"| total {cost:.4f} $",
        )
        by_label = defaultdict(
            lambda: [0, 0, 0]
        )  # expected label -> [count, agent right, rules right]
        for x in L:
            p = by_label[x["expected"]]
            p[0] += 1
            p[1] += x["agent"] == x["expected"]
            p[2] += x["rules"] == x["expected"]
        print("by expected label (count | agent right | rules right):")
        for lbl, (e, a, r) in sorted(by_label.items()):
            print(f"  {lbl:15s} {e:3d} | {a:3d} | {r:3d}")
        errs = [x for x in L if x["agent"] != x["expected"]]
        if errs:
            print("agent errors:")
            for x in errs:
                print(
                    "  ",
                    x["snapshot_id"],
                    "expected",
                    x["expected"],
                    "| agent",
                    x["agent"],
                    "| stop",
                    x["stop"],
                )


if __name__ == "__main__":
    name = sys.argv[1]
    if "--report" not in sys.argv:
        launch(name)
    report(name)
