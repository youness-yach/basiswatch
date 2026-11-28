# test_graph.py: tests the graph's ROUTING with a fake agent (no API call, $0 cost).
import uuid

from langgraph.types import Command

import graph

graph.DECISIONS_FILE = (
    "data/decisions_test.jsonl"  # the tests do not write to the real decisions
)


def fake_agent(label, escalate=False, empty_parsed=False):
    # Returns a function that mimics run_agent with a chosen answer
    def f(sid):
        if empty_parsed:
            return {"parsed": None, "stop": "repetition", "cost_usd": 0.001}
        return {
            "parsed": {
                "label": label,
                "escalate": escalate,
                "justification": "j",
                "cited_figures": [],
            },
            "stop": "final",
            "cost_usd": 0.001,
        }

    return f


def launch(agent_fn, rules_lbl):
    graph.run_agent = agent_fn  # we replace the real agent with the fake one
    graph.rules_only = lambda sid: {
        "label": rules_lbl
    }  # and the rules with a fixed answer
    cfg = {"configurable": {"thread_id": uuid.uuid4().hex}}  # a fresh thread per case
    return cfg, graph.app.invoke({"snapshot_id": "X"}, cfg)


# case 1: agreement, no escalation -> no human
cfg, s = launch(fake_agent("NO_GAP"), "NO_GAP")
assert "__interrupt__" not in s and s["origin"] == "auto"

# case 2: disagreement -> pause, then resume
cfg, s = launch(fake_agent("NO_GAP"), "FEES")
assert "__interrupt__" in s
s = graph.app.invoke(Command(resume="reject"), cfg)
assert s["origin"] == "human" and s["human_decision"] == "reject"

# case 3: agreement but CANDIDATE (escalate) -> pause
cfg, s = launch(fake_agent("CANDIDATE", escalate=True), "CANDIDATE")
assert "__interrupt__" in s

# case 4: the agent failed (parsed None) -> pause
cfg, s = launch(fake_agent(None, empty_parsed=True), "NO_GAP")
assert "__interrupt__" in s

print("graph: 4 cases OK")
