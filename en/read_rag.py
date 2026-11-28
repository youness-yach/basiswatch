# read_rag.py: for the last 60 runs (the `rag` run): queries sent to the tool, context, sources, repairs
import json

with open("data/traces.jsonl", encoding="utf-8") as f:
    runs = [json.loads(l) for l in f][
        -60:
    ]  # the last 60 lines = the last complete run

calls = 0
for r in runs:
    queries = [
        t["arguments"].get("query")
        for e in r["trace"]
        for t in e["tools"]
        if t["name"] == "search_issuer_terms"
    ]
    if queries:
        calls += 1
        o = r["parsed"] or {}
        print(r["snapshot_id"], "|", o.get("label"), "| queries:", queries)
        print("   context  :", o.get("issuer_context"))
        print("   sources  :", o.get("doc_sources"))
print(f"\n{calls} snapshots out of {len(runs)} called the tool\n")

# The error shown to the model is in the trace (fixed_error), not in validation_error
for r in runs:
    for e in r["trace"]:
        if e.get("iteration") == "repair":
            print("REPAIR", r["snapshot_id"], "|", e["fixed_error"])
