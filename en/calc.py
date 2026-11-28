# calc.py · B1.4: pure calculations. No network, no files, no LLM (A4).
from datetime import datetime
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")  # handles winter / summer time on its own
HOLIDAYS = {"2026-11-26"}  # Thanksgiving; to be checked against the NYSE calendar

# Session boundaries, in minutes since midnight (New York time)
OPEN_PRE = 4 * 60  # 240  -> 04:00
OPEN_REG = 9 * 60 + 30  # 570  -> 09:30
CLOSE_REG = 16 * 60  # 960  -> 16:00
CLOSE_AFTER = 20 * 60  # 1200 -> 20:00


def avg_price_for_size(levels, q_usd):
    """Average price to execute q_usd dollars by walking the book from the best level to the worst.
    levels: list of [price, volume, timestamp]; price and volume are strings, as received from Kraken.
    Returns None if the book is too thin to absorb q_usd."""
    remaining = q_usd  # dollars still to execute
    units = 0.0  # token units obtained
    for price_txt, volume_txt, _ts in levels:
        price = float(
            price_txt
        )  # conversion to a number HERE only, at calculation time
        level_value = price * float(volume_txt)  # dollars available at this level
        taken = min(
            remaining, level_value
        )  # the smaller of what remains and what the level offers
        units += taken / price
        remaining -= taken
        if (
            remaining <= 1e-9
        ):  # never "== 0" with floats: rounding crumbs remain
            break
    if remaining > 1e-9:
        return None  # book exhausted before reaching q_usd
    return q_usd / units  # dollars spent ÷ units obtained = average price


def gross_gap_bp(token_price, underlying_price):
    """Gap in basis points (bp): 1 bp = 0.01 %. Positive = the token is more expensive than the underlying."""
    gap = token_price - underlying_price
    gross_gap = gap / underlying_price * 10000
    return gross_gap


def net_gap_bp(side, avg_token_price, underlying_price, fees_bp, half_spread_ref_bp=0.0):
    """side: "token_cheap" or "token_rich". NET gap in bp, after fees and the underlying's half-spread."""
    if side == "token_cheap":
        gross = (
            underlying_price / avg_token_price - 1
        ) * 10000  # your turn: see the example above
    elif side == "token_rich":
        gross = (avg_token_price / underlying_price - 1) * 10000  # your turn: the opposite side
    else:
        raise ValueError(
            f"unknown side: {side}"
        )  # an unknown word must fail loudly
    return gross - fees_bp - half_spread_ref_bp


def spread_bp(ask_price, bid_price):
    """Ask − bid spread in bp, relative to the mid. It is the cost of a round trip at this size."""
    mid = (ask_price + bid_price) / 2
    return (ask_price - bid_price) / mid * 10000


def session_us(dt_utc):
    # 1. Same instant, expressed in New York time (we keep the result!)
    dt_ny = dt_utc.astimezone(NY)

    # 2. Three numbers to compare
    minutes = dt_ny.hour * 60 + dt_ny.minute
    day = dt_ny.weekday()
    date_txt = dt_ny.date().isoformat()

    # 3. The cases that override everything: weekend (Fri 20:00 -> Sun 20:00), then holiday
    if (
        (day == 4 and minutes >= CLOSE_AFTER)
        or day == 5
        or (day == 6 and minutes < CLOSE_AFTER)
    ):
        return "weekend"
    if date_txt in HOLIDAYS:
        return "holiday"
    if minutes >= OPEN_PRE and minutes < OPEN_REG:
        return "pre_market"
    if minutes >= OPEN_REG and minutes < CLOSE_REG:
        return "regular"
    if minutes >= CLOSE_REG and minutes < CLOSE_AFTER:
        return "after_hours"
    if minutes >= CLOSE_AFTER or minutes < OPEN_PRE:
        return "overnight"
