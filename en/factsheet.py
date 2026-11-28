# factsheet.py: raw sheet per snapshot, WITHOUT the agent's or the rules' label (blind labelling).
# Usage: python factsheet.py                       (all snapshots in data/snapshots.jsonl)
#        python factsheet.py 20261123T193513Z_TSLA (a single one)
import json
import sys

from executor import execute_tool


def call(name, sid):
    text, _ = execute_tool(name, {"snapshot_id": sid})
    return json.loads(text)


def factsheet(sid):
    st = call("get_market_status", sid)
    q = call("get_underlying_quote", sid)
    lv = call("get_token_book", sid)
    b = call("compute_basis", sid)
    print(sid)
    print(
        "  session :",
        st.get("session"),
        "| market open :",
        st.get("us_market_open"),
        "| quote :",
        q.get("status", "present"),
    )
    print(
        "  bar age (min) :",
        q.get("bar_age_min"),
        "| book age (s) :",
        lv.get("max_update_age_s"),
        "| absorbed :",
        lv.get("absorbed"),
    )
    print(
        "  spread (bp) :",
        lv.get("spread_bp"),
        "| gross rich :",
        b.get("gross_gap_token_rich_bp"),
        "| gross cheap :",
        b.get("gross_gap_token_cheap_bp"),
    )
    print(
        "  net 10 bp rich :",
        b.get("net_token_rich_10"),
        "| net 10 bp cheap :",
        b.get("net_token_cheap_10"),
    )


if __name__ == "__main__":
    if len(sys.argv) > 1:
        ids = sys.argv[1:]
    else:
        ids = [
            json.loads(l)["snapshot_id"]
            for l in open("data/snapshots.jsonl", encoding="utf-8")
            if l.strip()
        ]
    for sid in ids:
        factsheet(sid)
