from executor import execute_tool

text, err = execute_tool(
    "get_market_status", {"snapshot_id": "20261122T162912Z_AAPL"}
)
assert err is False and '"session":"weekend"' in text

text, err = execute_tool("invented_tool", {"snapshot_id": "x"})
assert err is True and "unknown tool" in text

text, err = execute_tool("get_market_status", {})  # missing argument
assert err is True

# The model tries to choose Q: it must be ignored and replaced by Q_REF_USD (1000)
text, err = execute_tool(
    "get_token_book", {"snapshot_id": "20261122T162912Z_AAPL", "q_usd": 999999}
)
assert err is False and '"q_usd":1000' in text
print("executor: OK")
