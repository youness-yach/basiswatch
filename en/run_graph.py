# run_graph.py: runs the graph on ONE snapshot; if a human must decide, asks the question in the terminal.
# Usage: python run_graph.py 20261123T193513Z_TSLA
import json
import sys
import uuid

from langgraph.types import Command

from graph import app


def launch(snapshot_id):
    # unique thread_id per run: otherwise two runs of the same snapshot would share the same saved state
    cfg = {"configurable": {"thread_id": f"{snapshot_id}-{uuid.uuid4().hex[:6]}"}}
    output = app.invoke({"snapshot_id": snapshot_id}, cfg)
    while "__interrupt__" in output:  # as long as the graph is waiting for a human
        question = output["__interrupt__"][
            0
        ].value  # what human_validation passed to interrupt()
        print(json.dumps(question, ensure_ascii=False, indent=2))
        response = input("approve or reject? ").strip()
        output = app.invoke(
            Command(resume=response), cfg
        )  # same cfg = same thread_id: we resume THIS run
    return output


if __name__ == "__main__":
    final = launch(sys.argv[1])
    print(
        "origin:",
        final["origin"],
        "| agreement:",
        final["agreement"],
        "| cost:",
        final["cost_usd"],
    )
