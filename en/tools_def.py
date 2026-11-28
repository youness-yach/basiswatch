# tools_def.py: the five tools as the API receives them.
# The name, the description and the schema are SENT AND PAID FOR at each iteration of the loop (A3):
# one or two sentences per tool, no more.

# A single argument visible to the model. Q is not in it: it comes from config.py (Q_REF_USD).
ARG_SNAPSHOT = {
    "type": "object",
    "properties": {"snapshot_id": {"type": "string"}},
    "required": ["snapshot_id"],
}

TOOLS = [
    {
        "name": "get_market_status",
        "description": (
            "US session at the time of the snapshot (overnight, pre_market, regular, after_hours, "
            "weekend, holiday), market open or not, age of the stock's last price in hours, "
            "status of the token pair. Age None if no bar exists."
        ),
        "input_schema": ARG_SNAPSHOT,
    },
    {
        "name": "get_underlying_quote",
        "description": (
            "Last price of the underlying stock at the time of the snapshot: last_close, "
            "last_bar_time_utc, bar_age_min (minutes). "
            "If no bar exists, returns status 'absent' (missing data, not a zero price)."
        ),
        "input_schema": ARG_SNAPSHOT,
    },
    {
        "name": "get_token_book",
        "description": (
            "Token book for the reference size set by the configuration (not modifiable): "
            "avg_price_ask, avg_price_bid, spread_bp (round trip, in bp), "
            "max_update_age_s (seconds since the most recent book update), "
            "absorbed (false if the size exceeds the stored depth; the prices are then None)."
        ),
        "input_schema": ARG_SNAPSHOT,
    },
    {
        "name": "get_corporate_actions",
        "description": (
            "Corporate events (dividend, split...) on the underlying. Returns status and events. "
            "The status 'not_collected' means the information was NOT collected: "
            "it is not proof that there is no event; CORPORATE_EVENT then cannot be evaluated."
        ),
        "input_schema": ARG_SNAPSHOT,
    },
    {
        "name": "compute_basis",
        "description": (
            "Gaps between the token and the stock, in bp, for the reference size. "
            "token_rich: we sell the token at the average bid and buy the stock. "
            "token_cheap: we buy the token at the average ask and sell the stock. "
            "Fields: ref_price, gross_gap_token_rich_bp, gross_gap_token_cheap_bp, "
            "net_*_10 and net_*_80 (same gap after 10 bp or 80 bp of fees). "
            "Positive = profit. None values if the book does not absorb the size."
        ),
        "input_schema": ARG_SNAPSHOT,
    },
]
