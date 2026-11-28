# read_trace.py: prints, for the last 3 runs, the tools called at each iteration.
import json

with open("data/traces.jsonl", encoding="utf-8") as f:
    lines = f.readlines()

for line in lines[-3:]:
    r = json.loads(line)
    print(r["snapshot_id"], r["stop"])
    for e in r["trace"]:
        print(
            "  iteration",
            e["iteration"],
            [(o["name"], o.get("repetition", False)) for o in e["tools"]],
        )
