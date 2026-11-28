# try_rag.py: runs the agent on a few snapshots and prints the issuer context and the tools called
import sys
from agent import run_agent

for sid in sys.argv[1:]:
    r = run_agent(sid)
    o = r["parsed"] or {}
    print(sid, "|", r["stop"], "|", o.get("label"), "|", r["cost_usd"], "$")
    print("   context  :", o.get("issuer_context"))
    print("   sources  :", o.get("doc_sources"))
    print("   tools    :", [t["name"] for e in r["trace"] for t in e["tools"]])
