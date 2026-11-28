# agent.py: the loop. ONE snapshot_id in -> result + trace. A3: loop, state, stops.
import json

import anthropic
from dotenv import load_dotenv
from config import (
    MODEL,
    PRICE_INPUT,
    PRICE_OUTPUT,
    MAX_ITERATIONS,
    MAX_TOKENS_RUN,
    MAX_TOKENS_RESPONSE,
    EFFORT,
)
from prompt import SYSTEM_PROMPT
from tools_def import TOOLS
from executor import execute_tool
from schema import validate

import os

load_dotenv(override=True)
client = anthropic.Anthropic()


def repair(messages, invalid_text, error):
    """ONE repair attempt (A6). Returns (text, usage). No tools: we fix the FORM, we do not redo the investigation."""
    # Repair message: the validation error + an explicit instruction.
    # Without the instruction, the model (tools blocked by tool_choice none) sometimes stops
    # after its reasoning, without writing any text (observed: 1 attempt out of 2).
    error_content = (
        f"Your answer is invalid: {error}. Return the corrected JSON. "
        "Answer only with the JSON, without calling any tool."
    )
    messages = (
        messages
        + [  # `+` creates a NEW list: the caller's history stays intact
            {"role": "assistant", "content": invalid_text},
            {
                "role": "user",
                "content": error_content,
            },  # the variable defined just above
        ]
    )

    response = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS_RESPONSE,
        system=SYSTEM_PROMPT,
        tools=TOOLS,
        tool_choice={"type": "none"},
        messages=messages,
        output_config={"effort": EFFORT},
    )
    text = "".join(b.text for b in response.content if b.type == "text")
    return text, response.usage


def run_agent(snapshot_id):

    if os.environ.get("VARIANT") in ("plan", "fixed"):
        from agent_plan import run_plan  # late import: agent_plan imports agent

        return run_plan(snapshot_id)

    messages = [{"role": "user", "content": f"Classify snapshot {snapshot_id}."}]
    trace = []  # one entry per iteration: this is the audit (A6)
    final_text = None  # Initialise BEFORE the loop, otherwise NameError if we never reach "final"
    cumulative_tokens = 0
    seen_calls = set()  # (tool, arguments) pairs already requested
    n_tool_errors = 0
    stop = None  # stop reason: final, repetition, tool_errors, token_cap, iteration_cap
    seen_ids = (
        set()
    )  # ids of the passages returned by search_issuer_terms: only those can be cited

    for iteration in range(1, MAX_ITERATIONS + 1):
        response = client.messages.create(
            model=MODEL,
            max_tokens=MAX_TOKENS_RESPONSE,
            system=SYSTEM_PROMPT,
            tools=TOOLS,
            messages=messages,
            output_config={"effort": EFFORT},
        )
        u = response.usage
        cumulative_tokens += u.input_tokens + u.output_tokens

        entry = {
            "iteration": iteration,
            "stop_reason": response.stop_reason,
            "blocks": [b.type for b in response.content],
            "input_tokens": u.input_tokens,
            "output_tokens": u.output_tokens,
            "tools": [],
        }

        # Answer cut off by max_tokens: we NAME it, we do not wait for the JSON to fail further down
        if response.stop_reason == "max_tokens":
            final_text = "".join(b.text for b in response.content if b.type == "text")
            trace.append(entry)
            stop = "truncated_output"
            break

        # Normal end: no more tools requested. (stop_reason "max_tokens" would give a truncated JSON: B2.5 detects it)
        if response.stop_reason != "tool_use":
            final_text = "".join(b.text for b in response.content if b.type == "text")
            trace.append(entry)
            stop = "final"
            break

        # We keep ITS answer in the history, then reply to EACH tool_use
        messages.append({"role": "assistant", "content": response.content})
        results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            key = (block.name, json.dumps(block.input, sort_keys=True))
            if key in seen_calls:
                # We trace the repeated call BEFORE exiting: otherwise the audit does not show the cause
                entry["tools"].append(
                    {"name": block.name, "arguments": block.input, "repetition": True}
                )
                stop = "repetition"
                break
            seen_calls.add(
                key
            )  # without this line, the test above never triggers

            text, is_error = execute_tool(block.name, block.input)
            if is_error:
                n_tool_errors += 1  # counter created BEFORE the loop
                if n_tool_errors >= 2:
                    stop = "tool_errors"
                    break

            if block.name == "search_issuer_terms" and not is_error:
                seen_ids.update(p["id"] for p in json.loads(text)["passages"])

            # We keep what the model SAW: B4 will check that every cited figure is in there
            entry["tools"].append(
                {
                    "name": block.name,
                    "arguments": block.input,
                    "result": text,
                    "error": is_error,
                }
            )
            results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": text,
                    "is_error": is_error,
                }
            )

        trace.append(entry)
        if stop:  # exits the OUTER loop
            break
        messages.append({"role": "user", "content": results})
        if cumulative_tokens > MAX_TOKENS_RUN:
            stop = "token_cap"
            break
    else:
        stop = "iteration_cap"  # `else` of a for: runs if the loop NEVER hit `break`

    parsed = None  # the validated answer (dict), or None
    validation_error = None  # last validation error message, or None
    valid_first_try = None  # None = no final answer to validate
    initial_response = None  # the answer BEFORE repair, kept for the audit

    if stop == "final":
        obj, validation_error = validate(
            final_text, snapshot_id, seen_ids
        )  # validate returns a PAIR
        valid_first_try = validation_error is None

        if validation_error is not None:
            initial_response = final_text
            # The 3rd argument is the VALIDATION message (not `is_error`, which comes from the tools)
            repaired_text, usage_resp = repair(messages, final_text, validation_error)
            trace.append(
                {
                    "iteration": "repair",
                    "input_tokens": usage_resp.input_tokens,  # read by the cost calculation further down
                    "output_tokens": usage_resp.output_tokens,
                    "tools": [],
                    "fixed_error": validation_error,  # what we showed the model
                }
            )
            cumulative_tokens += usage_resp.input_tokens + usage_resp.output_tokens
            final_text = repaired_text
            obj, validation_error = validate(
                final_text, snapshot_id, seen_ids
            )  # we REVALIDATE: a single repair

        if validation_error is None:
            parsed = obj.model_dump()
        else:
            stop = "invalid_json"

    # Actual cost: we add up what the trace recorded, then convert
    tokens_in = sum(e["input_tokens"] for e in trace)
    tokens_out = sum(e["output_tokens"] for e in trace)
    cost_usd = (tokens_in * PRICE_INPUT + tokens_out * PRICE_OUTPUT) / 1_000_000

    result = {
        "snapshot_id": snapshot_id,
        "stop": stop,
        "response": final_text,
        "initial_response": initial_response,  # None if no repair
        "valid": parsed is not None,
        "valid_first_try": valid_first_try,
        "validation_error": validation_error,
        "parsed": parsed,
        "tokens": cumulative_tokens,
        "cost_usd": round(cost_usd, 6),
        "trace": trace,
    }

    with open("data/traces.jsonl", "a", encoding="utf-8") as f:
        f.write(
            json.dumps(result, ensure_ascii=False) + "\n"
        )  # one line = one run
    return result
