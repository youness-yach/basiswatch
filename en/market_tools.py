# market_tools.py: the agent's five tools. Read only: no network, no writes (A5, A6).
import json
from calc import avg_price_for_size, spread_bp, net_gap_bp, session_us
import os
from datetime import datetime

FILE = "data/snapshots.jsonl"
SYNTH_FILE = "data/snapshots_synth.jsonl"  # built edge cases (B4.2); this file may not exist


def load_snapshot(snapshot_id):
    """Returns the snapshot dictionary, or None if it does not exist. Never raises an exception."""
    for filepath in (
        FILE,
        SYNTH_FILE,
    ):  # first the real snapshots, then the synthetic ones
        if not os.path.exists(
            filepath
        ):  # no synthetic file: move on to the next
            continue
        with open(filepath, encoding="utf-8") as f:
            for line in f:
                if not line.strip():  # ignores a possible empty line
                    continue
                snap = json.loads(line)
                if snap["snapshot_id"] == snapshot_id:
                    return snap
    return None


CLOSED_SESSIONS = (
    "overnight",
    "weekend",
    "holiday",
)  # everything else = the market is quoting (pre/after included)


def get_market_status(snapshot_id):
    """US session at the time of the book + age of the underlying's last price."""
    snap = load_snapshot(snapshot_id)
    if snap is None:
        # an error is DATA: the model reads it, nothing crashes
        return {"error": f"unknown snapshot: {snapshot_id}"}

    # 1. Reference instant = the BOOK call (not collected_at_utc, which is the start of the pass)
    t_book = datetime.fromisoformat(snap["token"]["depth_call_at_utc"])

    # 2. Session
    session = session_us(t_book)

    # 3. Age of the underlying's last price, in hours
    bars = snap["underlying"]["last_bars"]
    if len(bars) == 0:
        age_h = None  # missing data: never 0!
    else:
        t_bar = datetime.fromisoformat(
            bars[-1]["time_utc"]
        )  # LAST bar, whatever the volume
        age_h = round((t_book - t_bar).total_seconds() / 3600, 2)

    return {
        "snapshot_id": snapshot_id,
        "session": session,
        "us_market_open": session not in CLOSED_SESSIONS,
        "underlying_age_h": age_h,
        "token_pair_status": snap["token"]["meta"]["pair_status"],
    }


def get_underlying_quote(snapshot_id):
    snap = load_snapshot(snapshot_id)
    if snap is None:
        # an error is DATA: the model reads it, nothing crashes
        return {"error": f"unknown snapshot: {snapshot_id}"}

    t_book = datetime.fromisoformat(snap["token"]["depth_call_at_utc"])

    bars = snap["underlying"]["last_bars"]

    # 1. Absence first: we only touch [-1] once we know it exists
    if len(bars) == 0:
        return {"snapshot_id": snapshot_id, "status": "absent"}

    # 2. We keep the whole BAR (a dict), then extract the fields from it
    bar = bars[-1]
    t_bar = datetime.fromisoformat(bar["time_utc"])

    # 3. Age in MINUTES (the STALE_DATA thresholds will be in minutes)
    age_min = round((t_book - t_bar).total_seconds() / 60, 2)

    return {
        "snapshot_id": snapshot_id,
        "last_close": round(bar["close"], 4),  # 4 decimals: fewer tokens
        "last_bar_time_utc": bar["time_utc"],  # text, not datetime
        "bar_age_min": age_min,
    }


from calc import avg_price_for_size, spread_bp


def get_token_book(snapshot_id, q_usd):

    # 1. Type first, value second (None <= 0 would crash before `is None`)
    if not isinstance(q_usd, (int, float)) or q_usd <= 0:
        return {"error": f"invalid q_usd: {q_usd!r} (number > 0 expected)"}

    snap = load_snapshot(snapshot_id)
    if snap is None:
        # an error is DATA: the model reads it, nothing crashes
        return {"error": f"unknown snapshot: {snapshot_id}"}

    # Book instant, with time zone (same line as in get_market_status)
    t_book = datetime.fromisoformat(snap["token"]["depth_call_at_utc"])

    # Most recent update of the WHOLE book: `asks + bids` glues the two lists together,
    # and for each level we read its 3rd field (level[2] = Unix seconds)
    last_ts = max(
        level[2] for level in snap["token"]["asks"] + snap["token"]["bids"]
    )

    # Age in whole seconds; max(0, ...) absorbs a possible 1 s clock skew
    max_update_age_s = max(0, round(t_book.timestamp() - last_ts))

    avg_price_ask = avg_price_for_size(snap["token"]["asks"], q_usd)
    avg_price_bid = avg_price_for_size(snap["token"]["bids"], q_usd)

    absorbed = avg_price_ask is not None and avg_price_bid is not None

    spread = round(spread_bp(avg_price_ask, avg_price_bid), 2) if absorbed else None

    return {
        "snapshot_id": snapshot_id,
        "q_usd": q_usd,
        "avg_price_ask": (
            round(avg_price_ask, 4) if avg_price_ask is not None else None
        ),
        "avg_price_bid": (
            round(avg_price_bid, 4) if avg_price_bid is not None else None
        ),
        "spread_bp": (spread if spread is not None else None),
        "max_update_age_s": max_update_age_s,
        "absorbed": absorbed,
    }


def get_corporate_actions(snapshot_id):
    snap = load_snapshot(snapshot_id)
    if snap is None:
        # an error is DATA: the model reads it, nothing crashes
        return {"error": f"unknown snapshot: {snapshot_id}"}

    return {"snapshot_id": snapshot_id, "status": "not_collected", "events": []}


from config import FEE_SCENARIOS_BP


def compute_basis(snapshot_id, q_usd):

    if not isinstance(q_usd, (int, float)) or q_usd <= 0:
        return {"error": f"invalid q_usd: {q_usd!r} (number > 0 expected)"}

    snap = load_snapshot(snapshot_id)
    if snap is None:
        # an error is DATA: the model reads it, nothing crashes
        return {"error": f"unknown snapshot: {snapshot_id}"}

    # 1. Absence first: we only index [-1] once we know the list is not empty
    bars = snap["underlying"]["last_bars"]
    if len(bars) == 0:
        return {"snapshot_id": snapshot_id, "status": "absent"}  # `return` required
    ref_price = bars[-1]["close"]

    # 2. Average prices; None = Q not absorbed. `absorbed` is computed BEFORE the gaps.
    ask_price = avg_price_for_size(snap["token"]["asks"], q_usd)
    bid_price = avg_price_for_size(snap["token"]["bids"], q_usd)
    absorbed = ask_price is not None and bid_price is not None

    # 3. Everything None by default: an unabsorbed book returns Nones, never zeros
    result = {
        "snapshot_id": snapshot_id,
        "q_usd": q_usd,
        "ref_price": round(ref_price, 4),
        "gross_gap_token_rich_bp": None,
        "gross_gap_token_cheap_bp": None,
        "absorbed": absorbed,
    }
    for fees in FEE_SCENARIOS_BP:
        result[f"net_token_rich_{fees}"] = None
        result[f"net_token_cheap_{fees}"] = None

    # 4. We only compute if both sides exist
    if absorbed:
        # gross = net with 0 fees (a single formula, in calc.py)
        result["gross_gap_token_rich_bp"] = round(
            net_gap_bp("token_rich", bid_price, ref_price, 0), 2
        )
        result["gross_gap_token_cheap_bp"] = round(
            net_gap_bp("token_cheap", ask_price, ref_price, 0), 2
        )
        for fees in FEE_SCENARIOS_BP:
            result[f"net_token_rich_{fees}"] = round(
                net_gap_bp("token_rich", bid_price, ref_price, fees), 2
            )
            result[f"net_token_cheap_{fees}"] = round(
                net_gap_bp("token_cheap", ask_price, ref_price, fees), 2
            )

    return result


from rag import search  # B5: search in the issuers' documents


def search_issuer_terms(query):
    """Searches the issuer's documents (Kraken / Backed). Returns at most 3 passages with their identifier."""
    # Like the other tools: an invalid input is error DATA, not an exception
    if not isinstance(query, str) or not query.strip():
        return {"error": f"invalid query: {query!r} (non-empty text expected)"}
    passages = search(query, k=3)
    # no match: the model must say so, not invent
    # we only return the identifier and the text: every extra field is tokens paid at each iteration
    return {
        "query": query,
        "passages": [{"id": p["id"], "text": p["text"]} for p in passages],
    }
