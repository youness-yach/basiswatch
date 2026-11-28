# try_context.py: agent (loop unchanged) + context step
from agent import run_agent
from context import add_context

CASES = [
    "SYNTH-03_SPY",
    "SYNTH-04_AAPL",
    "SYNTH-05_AAPL",
    "SYNTH-06_SPY",
    "SYNTH-07_MSFT",
    "SYNTH-08_TSLA",
    "SYNTH-09_SPY",
    "SYNTH-10_NVDA",
    "20261124T193020Z_AAPL",
    "20261122T172135Z_SPY",
]  # the last two: controls, no context expected
for sid in CASES:
    r = run_agent(sid)
    c = add_context(r["parsed"])
    lbl = (r["parsed"] or {}).get("label")
    print(
        sid,
        "|",
        r["stop"],
        "|",
        lbl,
        "| agent",
        r["cost_usd"],
        "$ | context",
        round(c["cost_usd"], 6),
        "$",
    )
    print("   query    :", c["query"])
    print("   context  :", c["issuer_context"])
    print("   sources  :", c["doc_sources"])
