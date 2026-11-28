# read_repetitions.py: for each run stopped on "repetition", prints the tools called at each iteration.
import json

for line in open("data/traces.jsonl", encoding="utf-8"):
    r = json.loads(line)
    if r["stop"] != "repetition":
        continue
    print(r["snapshot_id"], "| iterations:", len(r["trace"]))
    for it in r["trace"]:
        # each tool is printed with "REPEATED" if the loop refused it (same tool and arguments as before)
        market_tools = [
            (o["name"], "REPEATED" if o.get("repetition") else "ok")
            for o in it.get("tools", [])
        ]
        print(
            "  iteration",
            it["iteration"],
            "|",
            it.get("stop_reason"),
            "|",
            it.get("blocks"),
            "|",
            market_tools,
        )
