# executor.py: runs the tool requested by the model. It is YOUR code that runs it, not the model (A3).
import json
from config import Q_REF_USD
from market_tools import (
    get_market_status,
    get_underlying_quote,
    get_token_book,
    get_corporate_actions,
    compute_basis,
    search_issuer_terms,
)

# Name seen by the model -> Python function
FUNCTIONS = {
    "get_market_status": get_market_status,
    "get_underlying_quote": get_underlying_quote,
    "get_token_book": get_token_book,
    "get_corporate_actions": get_corporate_actions,
    "compute_basis": compute_basis,
    "search_issuer_terms": search_issuer_terms,
}
# These two tools receive Q from the config, NEVER from the model
WITH_Q = {"get_token_book", "compute_basis"}


def execute_tool(name, arguments):
    """Returns (json_text, is_error). Never raises an exception: an error is data."""
    # 1. Unknown tool: we tell the model, nothing crashes (stop rule A6: 2 errors -> escalation)
    if name not in FUNCTIONS:
        return (
            json.dumps({"error": f"unknown tool: {name}"}, ensure_ascii=False),
            True,
        )

    # search_issuer_terms takes a text query (no snapshot_id): handled before the snapshot_id check
    if name == "search_issuer_terms":
        try:
            result = search_issuer_terms(arguments.get("query"))
        except Exception as e:
            result = {"error": f"exception in {name} : {e}"}
        text = json.dumps(result, ensure_ascii=False, separators=(",", ":"))
        return text, ("error" in result)

    # 2. snapshot_id: .get() returns None if it is missing (arguments["..."] would raise KeyError)
    snapshot_id = arguments.get("snapshot_id")
    if not isinstance(snapshot_id, str) or snapshot_id == "":
        return (
            json.dumps(
                {"error": "snapshot_id missing or invalid"}, ensure_ascii=False
            ),
            True,
        )

    # 3-4. Protected call: an exception in a tool becomes data, not a crash
    try:
        function = FUNCTIONS[
            name
        ]  # `name` is a TEXT; the FUNCTION is in the dictionary
        if name in WITH_Q:
            result = function(
                snapshot_id, Q_REF_USD
            )  # Q comes from the config, never from the model
        else:
            result = function(snapshot_id)
    except Exception as e:
        result = {
            "error": f"exception in {name} : {e}"
        }  # a text, hence JSON-compatible

    # 5. A single `return` for all cases: (compact JSON text, is_error)
    text = json.dumps(result, ensure_ascii=False, separators=(",", ":"))
    return text, ("error" in result)
