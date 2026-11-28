from agent import repair
from schema import validate
from executor import execute_tool


def real_history(sid):
    """Rebuilds the history of a real run: the request, then 2 tool turns with the REAL results
    (same functions as the agent: no API call here, hence zero cost)."""
    messages = [{"role": "user", "content": f"Classify snapshot {sid}."}]
    turns = [  # one turn = the tools called IN PARALLEL by the model (as in the prompt's cascade)
        ["get_market_status", "get_underlying_quote"],
        ["get_token_book", "get_corporate_actions", "compute_basis"],
    ]
    n = 0
    for names in turns:
        calls, results = [], []  # the assistant message, then the user message
        for name in names:
            n += 1
            call_id = f"toolu_test_{n}"  # unique id; the tool_result MUST repeat it
            json_text, _ = execute_tool(name, {"snapshot_id": sid})
            calls.append(
                {
                    "type": "tool_use",
                    "id": call_id,
                    "name": name,
                    "input": {"snapshot_id": sid},
                }
            )
            results.append(
                {"type": "tool_result", "tool_use_id": call_id, "content": json_text}
            )
        messages.append({"role": "assistant", "content": calls})
        messages.append({"role": "user", "content": results})
    return messages


SID = "20261123T193513Z_MSFT"
fixture = open("data/fixture_response_msft.json", encoding="utf-8").read()

broken_text = fixture.replace("NO_GAP", "NOTHING")  # injected fault
obj, err = validate(broken_text, SID)
print(repr(err))  # repr shows '' (empty) or ' ' (spaces) or truncated JSON
assert obj is None

messages = real_history(
    SID
)  # history with tools: the model can check its figures
repaired_text, usage = repair(messages, broken_text, err)
obj2, err2 = validate(repaired_text, SID)
print(
    "error after repair:",
    err2,
    "| tokens:",
    usage.input_tokens,
    usage.output_tokens,
)
print(repr(err2))  # repr shows '' (empty) or ' ' (spaces) or truncated JSON
assert err2 is None
print("repair: OK")
