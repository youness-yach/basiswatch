# agent_plan.py: "planner / executor / writer" variant (B5, optional),
# to compare with the loop in agent.py on the same 60 snapshots.
# 1) one call plans the tools WITHOUT seeing the data; 2) the CODE runs them;
# 3) a second call, without tools, writes the JSON from ALL the results.
# No loop: no repetition possible, but no early stop and no reaction to a tool error.
import json
import time

from agent import client
from config import MODEL, EFFORT, PRICE_INPUT, PRICE_OUTPUT, MAX_TOKENS_RESPONSE
from executor import execute_tool
from prompt import SYSTEM_PROMPT
from schema import validate, strip_fences
from tools_def import TOOLS

import os

SYSTEM_PLAN = (
    "You plan the analysis of a market snapshot (Kraken xStocks against the underlying stock). "
    "You do not see the data: you only choose which tools to run, and in which order.\n"
    "Available tools:\n"
    + "\n".join(f"- {t['name']} : {t['description']}" for t in TOOLS)
    + '\nAnswer only with a JSON object: {"tools": ["name", ...]}.'
)

SYSTEM_DRAFT = (
    SYSTEM_PROMPT
    + "\n\nThe results of all the tools are provided to you in the message: "
    "do not call any tool, write the final JSON directly."
)


def cost(usage):
    return (
        usage.input_tokens * PRICE_INPUT + usage.output_tokens * PRICE_OUTPUT
    ) / 1_000_000


def plan_tools(snapshot_id):
    resp = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS_RESPONSE,
        system=SYSTEM_PLAN,
        messages=[{"role": "user", "content": f"snapshot_id: {snapshot_id}"}],
        output_config={"effort": EFFORT},
    )
    text = "".join(b.text for b in resp.content if b.type == "text")
    try:
        market_tools = json.loads(strip_fences(text))["tools"]
    except Exception:
        market_tools = []
    known_names = {t["name"] for t in TOOLS}
    market_tools = list(
        dict.fromkeys(o for o in market_tools if o in known_names)
    )  # the code rejects an invented name, removes duplicates
    return market_tools, resp.usage  # in plan_tools


def call_tool(name, snapshot_id):
    # ASSUMPTION 1: same call as in agent.py (result text, error flag)
    text, is_error = execute_tool(name, {"snapshot_id": snapshot_id})
    return text, is_error


def draft(snapshot_id, results):
    content = f"snapshot_id: {snapshot_id}\nTool results:\n" + "\n".join(
        f"[{name}] {text}" for name, text in results
    )
    resp = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS_RESPONSE,
        system=SYSTEM_DRAFT,
        messages=[{"role": "user", "content": content}],
        output_config={"effort": EFFORT},
    )
    text = "".join(b.text for b in resp.content if b.type == "text")
    return text, resp.stop_reason, resp.usage  # in draft


def verify(text, snapshot_id):
    # validate returns a PAIR (Pydantic model, error): same convention as in agent.py
    obj, error = validate(text, snapshot_id)
    if error is None:
        return obj.model_dump(), None  # dict, like the loop's parsed object
    return None, error


def run_plan(snapshot_id):
    begin = time.time()
    if os.environ.get("VARIANT") == "fixed":
        market_tools, total_cost, tokens = (
            [t["name"] for t in TOOLS],
            0.0,
            0,
        )  # no planner: the code chooses
    else:
        market_tools, usage_plan = plan_tools(snapshot_id)
        total_cost = cost(usage_plan)
        tokens = usage_plan.input_tokens + usage_plan.output_tokens
    res = {
        "stop": None,
        "parsed": None,
        "initial_response": None,
        "valid_first_try": False,
        "validation_error": None,
        "plan": market_tools,
        "iterations": 2,
    }
    results = []
    if not market_tools:
        res["stop"] = "invalid_plan"
    else:
        for name in market_tools:
            text, _ = call_tool(name, snapshot_id)
            results.append((name, text))
        text, llm_stop, usage_draft = draft(snapshot_id, results)
        total_cost += cost(usage_draft)
        tokens += usage_draft.input_tokens + usage_draft.output_tokens
        res["initial_response"] = text
        if llm_stop == "max_tokens":
            res["stop"] = "truncated_output"
        else:
            parsed, error = verify(text, snapshot_id)
            res.update(
                parsed=parsed,
                validation_error=error,
                valid_first_try=parsed is not None,
                stop="final" if parsed is not None else "invalid_json",
            )
    res["cost_usd"] = total_cost
    res["duration_s"] = time.time() - begin
    res["trace"] = [
        {"plan": market_tools, "results": {name: text for name, text in results}}
    ]
    res["tokens"] = tokens  # input + output, both calls
    res["snapshot_id"] = snapshot_id
    res["valid"] = res["parsed"] is not None
    res["response"] = res["initial_response"]
    with open("data/traces_plan.jsonl", "a") as f:
        f.write(
            json.dumps(
                {"snapshot_id": snapshot_id, **res}, ensure_ascii=False, default=str
            )
            + "\n"
        )
    return res
