# rules.py: the prompt's cascade applied IN CODE, without LLM (B3 critique and B4 comparison baseline).
import json

from config import CANDIDATE_MARGIN_BP, BAR_THRESHOLD_MIN, BOOK_THRESHOLD_S
from executor import execute_tool


def rules_only(snapshot_id):
    """Returns {"label": ..., "escalate": ...} by applying rules 1 to 8 in order."""

    def call(name):
        # execute_tool returns (json_text, is_error); we decode the JSON into a dictionary
        text, _ = execute_tool(name, {"snapshot_id": snapshot_id})
        return json.loads(text)

    status = call("get_market_status")
    quote = call("get_underlying_quote")

    # rule 1: no quote for the underlying -> UNCLASSIFIABLE (escalate)
    if quote.get("status") == "absent":
        return {"label": "UNCLASSIFIABLE", "escalate": True}

    # rule 2: market closed -> MARKET_CLOSED
    if not status["us_market_open"]:
        return {"label": "MARKET_CLOSED", "escalate": False}

    # rule 3: market open but data too old -> STALE_DATA
    # We only call the book here (after rules 1 and 2): it is the prompt's order, and it saves calls.
    # ">" as in the prompt (strictly older than the threshold); "or 0" avoids a TypeError if the age is None.
    book = call("get_token_book")
    bar_stale = quote["bar_age_min"] > BAR_THRESHOLD_MIN
    book_stale = (book.get("max_update_age_s") or 0) > BOOK_THRESHOLD_S
    if bar_stale or book_stale:
        return {"label": "STALE_DATA", "escalate": False}

    # rule 4: CORPORATE_EVENT. Events are not collected (get_corporate_actions returns
    # "not_collected"), so the rule can never trigger: deliberately absent for now.

    # rule 5: the book does not absorb the reference size -> LIQUIDITY
    if not book["absorbed"]:
        return {"label": "LIQUIDITY", "escalate": False}

    # rules 6 to 8: we compare the gaps with the margin. Here absorbed is true, so the gaps are numbers.
    base = call("compute_basis")
    grosses = [base["gross_gap_token_rich_bp"], base["gross_gap_token_cheap_bp"]]
    nets = [
        base["net_token_rich_10"],
        base["net_token_cheap_10"],
    ]  # nets for 10 bp of fees

    # rule 6: no gross gap reaches the margin -> NO_GAP (a negative gap is never a profit)
    if max(grosses) < CANDIDATE_MARGIN_BP:
        return {"label": "NO_GAP", "escalate": False}

    # rule 7: a gross reaches the margin but no net (after fees) does -> FEES
    if max(nets) < CANDIDATE_MARGIN_BP:
        return {"label": "FEES", "escalate": False}

    # rule 8: a net reaches the margin -> CANDIDATE (to be approved by a human)
    return {"label": "CANDIDATE", "escalate": True}
