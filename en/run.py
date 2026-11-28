# run.py: ONE command, from collection to report.
#   python run.py                       collects (5 tickers), classifies, critiques, validates if needed, writes the report
#   python run.py --replay              no collection: replays the last recorded batch of snapshots (the model needs the network)
#   python run.py --snapshot SYNTH-09_SPY   one or more specific snapshot_ids (real or synthetic)
#   python run.py --mode loop           the agent loop instead of the fixed sequence (default: fixed)
#   python run.py --note "text"         report description (otherwise generated)
# Run from the basiswatch/ folder (relative paths), with ANTHROPIC_API_KEY set.
import argparse
import json
import os
import subprocess
import sys
import time
import uuid

from langgraph.types import Command

import graph
from report_txt import write_report

SNAPSHOTS_FILE = "data/snapshots.jsonl"


def read_ids():
    with open(SNAPSHOTS_FILE, encoding="utf-8") as f:
        return [json.loads(l)["snapshot_id"] for l in f if l.strip()]


def collect():
    # collect.py is a flat script: we run it as a separate program, without modifying it.
    # The lines it appends to snapshots.jsonl are today's snapshots.
    before = read_ids()
    r = subprocess.run([sys.executable, "collect.py"])
    if r.returncode != 0:
        sys.exit("collect.py failed: nothing was classified.")
    new_ones = read_ids()[len(before) :]
    if not new_ones:
        sys.exit("collect.py added no snapshot: nothing to classify.")
    return new_ones


def last_ids():
    # the last batch = all snapshots with the same timestamp prefix as the last line
    ids = read_ids()
    batch = ids[-1].rsplit("_", 1)[0]
    return [i for i in ids if i.startswith(batch + "_")]


def ask(p):
    # p = what the human_validation node passed to interrupt()
    print("\n--- HUMAN VALIDATION ---")
    print(
        p["snapshot_id"],
        "| agent :",
        p["agent_label"],
        "| rules :",
        p["rules_label"],
    )
    print("critique :", p["critique"])
    print("justification :", p["justification"])
    print("cited figures:", p["cited_figures"])
    if p.get("issuer_context"):
        print("context :", p["issuer_context"])
    while True:
        resp = input("approve or reject? ").strip().lower()
        if resp in ("approve", "reject"):  # the two values the graph expects
            return resp


def process(sid):
    cfg = {
        "configurable": {"thread_id": uuid.uuid4().hex}
    }  # a fresh thread per case (as in test_graph.py)
    duration = 0.0  # machine time only: the human's wait is not counted
    begin = time.time()
    s = graph.app.invoke({"snapshot_id": sid}, cfg)
    duration += time.time() - begin
    if "__interrupt__" in s:  # the graph is waiting for a human
        intr = s["__interrupt__"][0]
        response = ask(
            getattr(intr, "value", intr)
        )  # the human thinks here: not counted
        begin = time.time()
        s = graph.app.invoke(Command(resume=response), cfg)
        duration += time.time() - begin
    s["duration_s"] = round(duration, 1)
    return s


def main():
    p = argparse.ArgumentParser(
        description="BasisWatch: from collection to report, in one command"
    )
    p.add_argument(
        "--replay",
        action="store_true",
        help="no collection: replays the last recorded batch",
    )
    p.add_argument("--snapshot", nargs="+", help="one or more specific snapshot_ids")
    p.add_argument("--mode", choices=["fixed", "loop"], default="fixed")
    p.add_argument("--note", help="report description (otherwise generated)")
    a = p.parse_args()

    if a.mode == "fixed":
        os.environ["VARIANT"] = "fixed"  # read by agent.py at each call
    else:
        os.environ.pop("VARIANT", None)

    if a.snapshot:
        ids = a.snapshot
    elif a.replay:
        ids = last_ids()
    else:
        ids = collect()

    print(f"{len(ids)} snapshot(s) to process, mode {a.mode}")
    results = []
    for sid in ids:
        s = process(sid)
        o = s.get("parsed") or {}
        print(
            sid,
            "|",
            o.get("label"),
            "| rules",
            s.get("rules_label"),
            "|",
            s.get("origin"),
            "|",
            s.get("stop"),
        )
        results.append(s)

    print("\nReport written:", write_report(results, a.mode, a.note))


if __name__ == "__main__":
    main()
