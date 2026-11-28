# graph.py: the BasisWatch LangGraph graph (B3).
# classify (LLM) -> critique (code) -> [human_validation] -> report
import json
from typing import TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from context import add_context, QUERY_BY_LABEL

from agent import run_agent  # the B2 loop, used as is as a node
from rules import rules_only  # the cascade in code, without LLM

DECISIONS_FILE = (
    "data/decisions.jsonl"  # one line per run; the tests redirect it elsewhere
)


# 1) THE STATE: everything the nodes exchange. Simple values (str, bool, dict): the checkpointer must be able to save them.
class State(TypedDict, total=False):
    snapshot_id: str  # input
    parsed: dict | None  # validated answer of the agent (None if the agent failed)
    stop: str  # stop reason of the loop ("final", "repetition", ...)
    cost_usd: float  # cost of the agent call
    rules_label: str | None  # label recomputed in code by the critique
    agreement: bool  # do agent and rules give the same label?
    critique_reason: str  # readable explanation of the critique
    human_decision: str  # "approve" or "reject", filled in on resume
    origin: str  # "auto" (no human) or "human"
    issuer_context: (
        str | None
    )  # context sentence taken from the issuer's documents (or None)
    doc_sources: list  # ids of the cited passages
    context_cost_usd: float  # cost of the context step


# 2) NODE classify: the LLM agent. We keep in the state only what the rest needs (the full trace is already in traces.jsonl).
def classify(state: State) -> dict:
    r = run_agent(state["snapshot_id"])
    return {"parsed": r["parsed"], "stop": r["stop"], "cost_usd": r["cost_usd"]}


# 3) NODE critique: recomputes the label IN CODE and compares it with the model's.
def critique(state: State) -> dict:
    parsed = state["parsed"]
    try:
        rules = rules_only(state["snapshot_id"])["label"]
    except Exception as e:  # a tool in error must not crash the graph
        rules = None
        error = f"rules in error: {type(e).__name__}"
    if parsed is None:
        return {
            "rules_label": rules,
            "agreement": False,
            "critique_reason": f"agent without a valid answer (stop: {state['stop']})",
        }
    if rules is None:
        return {"rules_label": None, "agreement": False, "critique_reason": error}
    agreement = parsed["label"] == rules
    reason = (
        "agreement"
        if agreement
        else f"disagreement: agent {parsed['label']}, rules {rules}"
    )
    return {"rules_label": rules, "agreement": agreement, "critique_reason": reason}


# 4) CONDITIONAL EDGE: the CODE decides whether a human steps in.
def after_critique(state: State) -> str:
    if state["parsed"] is None or not state["agreement"] or state["parsed"]["escalate"]:
        return "human_validation"
    return "report"


# NODE context: the CODE triggers it only for FEES, LIQUIDITY, CANDIDATE (B5)
def context(state: State) -> dict:
    c = add_context(state["parsed"])
    return {
        "issuer_context": c["issuer_context"],
        "doc_sources": c["doc_sources"],
        "context_cost_usd": c["cost_usd"],
    }


def after_critique_or_context(state: State) -> str:
    parsed = state["parsed"]
    if parsed is not None and parsed["label"] in QUERY_BY_LABEL:
        return "context"
    return after_critique(state)  # otherwise, same decision as before


# 5) NODE human_validation: pause. interrupt() is deliberately the FIRST instruction:
#    on resume, the node restarts from its beginning (everything before it would run twice).
def human_validation(state: State) -> dict:
    parsed = state["parsed"] or {}
    response = interrupt(
        {
            "snapshot_id": state["snapshot_id"],
            "agent_label": parsed.get("label"),
            "rules_label": state["rules_label"],
            "critique": state["critique_reason"],
            "justification": parsed.get("justification"),
            "cited_figures": parsed.get("cited_figures"),
            "issuer_context": state.get("issuer_context"),
        }
    )
    return {"human_decision": response}


# 6) NODE report: writes the final decision (one line per run) to DECISIONS_FILE.
def report(state: State) -> dict:
    parsed = state["parsed"] or {}
    origin = "human" if "human_decision" in state else "auto"
    line = {
        "snapshot_id": state["snapshot_id"],
        "agent_label": parsed.get("label"),
        "rules_label": state["rules_label"],
        "agreement": state["agreement"],
        "origin": origin,
        "human_decision": state.get("human_decision"),
        "stop": state["stop"],
        "cost_usd": state["cost_usd"],
        "context_cost_usd": state.get("context_cost_usd", 0.0),
        "issuer_context": state.get("issuer_context"),
        "doc_sources": state.get("doc_sources", []),
    }
    with open(
        DECISIONS_FILE, "a", encoding="utf-8"
    ) as f:  # "a" = append, never overwrite
        f.write(json.dumps(line, ensure_ascii=False) + "\n")
    return {"origin": origin}


# 7) WIRING
g = StateGraph(State)
g.add_node("classify", classify)
g.add_node("critique", critique)
g.add_node("human_validation", human_validation)
g.add_node("report", report)
g.add_node("context", context)
g.add_edge(START, "classify")
g.add_edge("classify", "critique")
g.add_conditional_edges(
    "critique",
    after_critique_or_context,
    ["context", "human_validation", "report"],
)
g.add_conditional_edges("context", after_critique, ["human_validation", "report"])
g.add_edge("human_validation", "report")
g.add_edge("report", END)

app = g.compile(checkpointer=InMemorySaver())
