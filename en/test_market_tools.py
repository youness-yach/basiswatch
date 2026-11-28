from market_tools import get_market_status

r = get_market_status("20261122T162912Z_AAPL")
assert r["session"] == "weekend" and r["us_market_open"] is False
assert r["underlying_age_h"] == 39.59 and r["token_pair_status"] == "online"

assert get_market_status("20261122T162912Z_MSFT")["token_pair_status"] == "post_only"
assert (
    get_market_status("20261122T164041Z_AAPL")["underlying_age_h"] is None
)  # no bar
r = get_market_status("20261123T111348Z_AAPL")
assert r["session"] == "pre_market" and r["us_market_open"] is True
r = get_market_status("20261123T193513Z_AAPL")
assert r["session"] == "regular" and r["underlying_age_h"] == 0.01
assert "error" in get_market_status("does_not_exist")
print("get_market_status: OK")

############################################################

from market_tools import get_underlying_quote

r = get_underlying_quote(
    "20261122T162912Z_AAPL"
)  # weekend: bar frozen since Friday
assert r["last_close"] == 344.87
assert r["last_bar_time_utc"] == "2026-11-21T00:59:00+00:00"
assert r["bar_age_min"] == 2375.16  # 39 h 35 min 9 s

r = get_underlying_quote("20261123T193513Z_AAPL")  # market open
assert r["last_close"] == 350.11 and r["bar_age_min"] == 0.73

assert get_underlying_quote("20261122T164041Z_AAPL")["status"] == "absent"
assert "error" in get_underlying_quote("does_not_exist")
print("get_underlying_quote: OK")

############################################################

from market_tools import get_token_book

r = get_token_book("20261122T162912Z_AAPL", 1000)
assert r["absorbed"] is True
assert (
    2.0 < r["spread_bp"] < 3.0
)  # computed by hand: ≈ 2.4 bp (ask ≈ 349.695, bid ≈ 349.61)
assert (
    r["avg_price_ask"] > r["avg_price_bid"]
)  # an average ask is always above the average bid

r = get_token_book(
    "20261122T162912Z_AAPL", 10000000
)  # $10M: the book does not have this depth
assert r["absorbed"] is False and r["avg_price_ask"] is None and r["spread_bp"] is None

assert "error" in get_token_book("20261122T162912Z_AAPL", 0)
assert "error" in get_token_book("20261122T162912Z_AAPL", None)
assert "error" in get_token_book("does_not_exist", 1000)

r = get_token_book("20261122T162912Z_AAPL", 1000)
assert 0 <= r["max_update_age_s"] < 60
print("get_token_book: OK")

############################################################

from market_tools import get_corporate_actions

r = get_corporate_actions("20261122T162912Z_AAPL")
assert (
    r["status"] == "not_collected" and r["events"] == []
)  # missing data ≠ "no event"
assert "error" in get_corporate_actions("does_not_exist")  # unknown snapshot -> error
print("get_corporate_actions: OK")

############################################################

from market_tools import compute_basis

r = compute_basis("20261122T162912Z_AAPL", 1000)
assert r["absorbed"] is True
assert abs(r["gross_gap_token_rich_bp"] - 137.44) < 0.05
assert abs(r["gross_gap_token_cheap_bp"] - (-138.02)) < 0.05
assert abs(r["net_token_rich_10"] - 127.44) < 0.05
assert abs(r["net_token_rich_80"] - 57.44) < 0.05
assert abs(r["net_token_cheap_10"] - (-148.02)) < 0.05
assert abs(r["net_token_cheap_80"] - (-218.02)) < 0.05

assert (
    compute_basis("20261122T164041Z_AAPL", 1000)["status"] == "absent"
)  # no bar
r = compute_basis("20261122T162912Z_AAPL", 10_000_000)  # Q not absorbed
assert r["absorbed"] is False and r["net_token_rich_10"] is None
assert "error" in compute_basis("does_not_exist", 1000)
print("compute_basis: OK")


#####################

for q in (1000, 10_000, 10_000_000):
    a = get_token_book("20261122T162912Z_AAPL", q)["absorbed"]
    b = compute_basis("20261122T162912Z_AAPL", q)["absorbed"]
    assert a == b, f"inconsistency at q={q} : {a} / {b}"
print("absorbed consistency: OK")
