# test_calc.py: checks calc.py. Run from the basiswatch folder:  python test_calc.py
# Each test = one assert: computed value compared with an expected value COMPUTED BY HAND.
# If an assert is false, Python stops and prints the message. No print: a print checks nothing (A4, A5).
from calc import avg_price_for_size, gross_gap_bp, net_gap_bp

# ---------------------------------------------------------------------------
# Made-up books, checkable by hand. Level = [price, volume, timestamp]; the timestamp is not used here.
# Value of each asks level: 5 × 100.00 = 500; 10 × 100.10 = 1001; 20 × 100.30 = 2006. Total = $3507.
asks = [["100.00", "5", 0], ["100.10", "10", 0], ["100.30", "20", 0]]
# Bids (highest to lowest): 5 × 100.40 = 502; 10 × 100.30 = 1003; 20 × 100.00 = 2000.
bids = [["100.40", "5", 0], ["100.30", "10", 0], ["100.00", "20", 0]]

# ---------------------------------------------------------------------------
# avg_price_for_size: we NEVER compare two floats with ==, hence abs(a - b) < tolerance.

# Case 1: $500 fits exactly in the 1st level → average price = level price.
x = avg_price_for_size(asks, 500)
assert abs(x - 100.00) < 0.0001, f"case 1: expected 100.00, got {x}"

# Case 2: $1200.70 = $500 at level 1 (5 units) + $700.70 at level 2 (7 units) → 1200.70 / 12.
x = avg_price_for_size(asks, 1200.70)
assert abs(x - 100.058333) < 0.0001, f"case 2: expected 100.0583, got {x}"

# Case 3: $3005.50 crosses the 3 levels: 500 + 1001 + 1504.50 → 5 + 10 + 15 = 30 units → 3005.50 / 30.
x = avg_price_for_size(asks, 3005.50)
assert abs(x - 100.183333) < 0.0001, f"case 3: expected 100.1833, got {x}"

# Case 4: $10,000 exceeds the whole book ($3,507) → None, not an error and not zero.
x = avg_price_for_size(asks, 10000)
assert x is None, f"case 4: expected None, got {x}"

# Case 5: the book is absorbed EXACTLY ($3,507 = the whole book, 35 units) → 3507 / 35 = 100.2.
# Tests the function's 1e-9 tolerance: an exact "remaining == 0" could wrongly return None.
x = avg_price_for_size(asks, 3507)
assert x is not None and abs(x - 100.2) < 0.0001, f"case 5: expected 100.2, got {x}"

# Case 6: bids side, $1000 = $502 (5 units at 100.40) + $498 (498 / 100.30 = 4.9651 units) → 1000 / 9.9651.
x = avg_price_for_size(bids, 1000)
assert abs(x - 100.3502) < 0.0001, f"case 6: expected 100.3502, got {x}"

# ---------------------------------------------------------------------------
# gross_gap_bp: 1 bp = 0.01 %; (token_price / ref_price - 1) × 10,000.

# (349.65 − 344.87) / 344.87 = 1.386 % = 138.6 bp (your weekend example).
x = gross_gap_bp(349.65, 344.87)
assert (
    abs(x - 138.6) < 0.1
), f"gross_gap_bp(349.65, 344.87): expected 138.6, got {x}"

# Equal prices: zero gap.
x = gross_gap_bp(100, 100)
assert abs(x - 0) < 0.01, f"gross_gap_bp(100, 100): expected 0, got {x}"

# 101 against 100 = 1 % = 100 bp.
x = gross_gap_bp(101, 100)
assert abs(x - 100) < 0.01, f"gross_gap_bp(101, 100): expected 100, got {x}"

# Sign: token cheaper than the reference → negative. 99 against 100 = −1 % = −100 bp.
x = gross_gap_bp(99, 100)
assert abs(x + 100) < 0.01, f"gross_gap_bp(99, 100): expected -100, got {x}"

# ---------------------------------------------------------------------------
# net_gap_bp: gross minus fees (minus the underlying's half-spread, 0 by default).

# Token cheap: buy at the average ask price 100.0583, sell the stock at 100.15:
# gross = (100.15 / 100.0583 − 1) × 10,000 = +9.16; net with 10 bp of fees = −0.84. The gap is gone.
x = net_gap_bp("token_cheap", 100.0583, 100.15, 10)
assert abs(x - (-0.84)) < 0.01, f"token_cheap: expected -0.84, got {x}"

# Token rich: sell at the average bid price 100.3502, buy the stock at 100.15:
# gross = (100.3502 / 100.15 − 1) × 10,000 = +19.99; net with 10 bp of fees = +9.99.
x = net_gap_bp("token_rich", 100.3502, 100.15, 10)
assert abs(x - 9.99) < 0.01, f"token_rich: expected 9.99, got {x}"

# 5th argument (underlying half-spread): 19.99 − 10 − 5 = 4.99.
x = net_gap_bp("token_rich", 100.3502, 100.15, 10, 5)
assert abs(x - 4.99) < 0.01, f"token_rich with half-spread: expected 4.99, got {x}"

# Fees at 80 bp (Kraken Pro tier 1 scenario, taker): 19.99 − 80 = −60.01. The fees wipe out the gap.
x = net_gap_bp("token_rich", 100.3502, 100.15, 80)
assert abs(x - (-60.01)) < 0.01, f"token_rich at 80 bp: expected -60.01, got {x}"

# An unknown side must FAIL loudly, not return a silent number.
try:
    net_gap_bp("nonsense", 1, 1, 0)
    raise AssertionError("should have raised ValueError")
except ValueError:
    pass  # this is the expected failure

# ---------------------------------------------------------------------------
# POINT 3: to enable once spread_bp is fixed in calc.py (divided by the mid).
# To enable: uncomment this block AND the import line below.
from calc import spread_bp

#
# # ask 100.05 / bid 99.95: spread 0.10 on a mid of 100 = 0.1 % = 10 bp.
x = spread_bp(100.05, 99.95)
assert abs(x - 10) < 0.01, f"spread_bp(100.05, 99.95): expected 10, got {x}"
#
# # ask 101 / bid 99: spread 2 on a mid of 100 = 2 % = 200 bp.
x = spread_bp(101, 99)
assert abs(x - 200) < 0.01, f"spread_bp(101, 99): expected 200, got {x}"
#
# # AAPL, pass 1 ($1,000): (349.6965 − 349.6100) / 349.6532 = 2.47 bp.
x = spread_bp(349.6965, 349.6100)
assert abs(x - 2.47) < 0.01, f"spread_bp AAPL: expected 2.47, got {x}"

from datetime import datetime
from calc import session_us


def utc(txt):
    """'2026-11-22T16:29:12' -> datetime *with* UTC time zone (required for astimezone)."""
    return datetime.fromisoformat(txt + "+00:00")


assert session_us(utc("2026-11-22T16:29:12")) == "weekend"
assert session_us(utc("2026-11-23T14:30:00")) == "regular"
assert session_us(utc("2026-11-23T10:00:00")) == "pre_market"
assert session_us(utc("2026-11-23T14:29:59")) == "pre_market"
assert session_us(utc("2026-11-23T14:30:00")) == "regular"
assert session_us(utc("2026-11-23T21:00:00")) == "after_hours"
assert session_us(utc("2026-11-24T02:00:00")) == "overnight"
assert session_us(utc("2026-11-26T15:00:00")) == "holiday"
assert session_us(utc("2026-11-21T00:59:00")) == "after_hours"
assert session_us(utc("2026-11-21T01:00:00")) == "weekend"

print("all tests pass")
