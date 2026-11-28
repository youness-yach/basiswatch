# toy_graph.py: a mini-graph that reproduces the SHAPE of BasisWatch, without any API call ($0 cost).
from typing import TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt


# 1) THE STATE: the shared dictionary that all nodes read and fill in.
class State(
    TypedDict, total=False
):  # total=False: all keys are optional at the start
    snapshot_id: str  # input
    label: str  # filled in by the "classify" node
    escalate: bool  # filled in by the "classify" node
    human_decision: str  # filled in by the "human_validation" node
    status: str  # filled in by the "report" node


# 2) THE NODES: functions that receive the state and return only what they CHANGE.
def classify(state: State) -> dict:
    # In BasisWatch, this node will call run_agent(snapshot_id). Here: a fake decision.
    candidate = state["snapshot_id"].endswith("CANDIDATE")
    return {
        "label": "CANDIDATE" if candidate else "NO_GAP",
        "escalate": candidate,
    }


def human_validation(state: State) -> dict:
    # interrupt() STOPS the graph here and sends the payload out to the caller.
    # When resuming with Command(resume=X), interrupt() RETURNS X, and the node continues.
    response = interrupt(
        {"question": "Approve this alert?", "label": state["label"]}
    )
    return {"human_decision": response}


def report(state: State) -> dict:
    return {
        "status": f"{state['label']} | human: {state.get('human_decision', 'not required')}"
    }


# 3) THE CONDITIONAL EDGE: a CODE function that reads the state and returns the name of the next node.
def after_classify(state: State) -> str:
    return "human_validation" if state["escalate"] else "report"


# 4) THE WIRING
g = StateGraph(State)  # we declare the shape of the state
g.add_node("classify", classify)  # node name, function
g.add_node("human_validation", human_validation)
g.add_node("report", report)
g.add_edge(START, "classify")  # fixed edge: we start with "classify"
g.add_conditional_edges("classify", after_classify, ["human_validation", "report"])
g.add_edge("human_validation", "report")
g.add_edge("report", END)

# 5) THE CHECKPOINTER: saves the state after each node, under a thread_id.
#    Without it, interrupt() cannot resume: there would be nowhere to find the state again.
app = g.compile(checkpointer=InMemorySaver())

if __name__ == "__main__":
    # Case 1: no escalation, the graph runs to the end.
    cfg1 = {"configurable": {"thread_id": "run-1"}}  # one thread_id = one run
    print("case 1:", app.invoke({"snapshot_id": "S1_NO_GAP"}, cfg1))

    # Case 2: escalation, the graph stops in human_validation.
    cfg2 = {"configurable": {"thread_id": "run-2"}}
    output = app.invoke({"snapshot_id": "S2_CANDIDATE"}, cfg2)
    print("case 2, pause:", output)  # contains the key "__interrupt__"
    print("next node:", app.get_state(cfg2).next)  # ('human_validation',)

    # Resume: same thread_id, and Command(resume=...) provides the human's answer.
    print("case 2, resume:", app.invoke(Command(resume="valid"), cfg2))
