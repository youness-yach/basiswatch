# make_edge_cases.py: builds SYNTHETIC snapshots (edge cases) from real snapshots.
# Why: the real data only exercise 3 of the 7 labels. We modify a real snapshot so that the
# correct label is KNOWN BY CONSTRUCTION. Outputs: data/snapshots_synth.jsonl and data/labels_synth.csv.
# NEVER touches data/snapshots.jsonl. Can be rerun: both output files are rewritten from scratch.
import copy
import csv
import json
from datetime import datetime, timedelta

from config import Q_REF_USD

BASE_RUN = "20261124T143521Z"  # reference pass: regular session, fresh data, absorbing books

# ---------- 1) Loading the real snapshots ----------
real_ones = {}
for line in open("data/snapshots.jsonl", encoding="utf-8"):
    if line.strip():
        s = json.loads(line)
        real_ones[s["snapshot_id"]] = s


# ---------- 2) Control calculation: average execution price for Q dollars (book = [price, quantity, timestamp]) ----------
def avg_price(levels, q_usd):
    remaining, qty = q_usd, 0.0
    for p, q, _ in levels:
        p, q = float(p), float(q)
        usd = min(remaining, p * q)  # dollars taken at this level
        qty += usd / p  # quantity obtained
        remaining -= usd
        if remaining <= 1e-9:
            return q_usd / qty  # average price = dollars spent / quantity obtained
    return None  # book exhausted: size not absorbed


# ---------- 3) The transformations (each one modifies a COPY of the snapshot) ----------
def age_bar(s, minutes):
    """Moves back the time of all bars: the last bar becomes old -> STALE_DATA."""
    u = s["underlying"]
    for b in u["last_bars"]:
        b["time_utc"] = (
            datetime.fromisoformat(b["time_utc"]) - timedelta(minutes=minutes)
        ).isoformat()
    u["last_bar_with_volume_utc"] = (
        datetime.fromisoformat(u["last_bar_with_volume_utc"])
        - timedelta(minutes=minutes)
    ).isoformat()


def age_book(s, seconds):
    """Moves back the timestamp of all book levels: stale book -> STALE_DATA."""
    for quote in ("asks", "bids"):
        for level in s["token"][quote]:
            level[2] -= seconds


def drain_book(s, usd_total):
    """Shrinks the quantities so that each side is worth less than Q dollars -> LIQUIDITY."""
    for quote in ("asks", "bids"):
        levels = s["token"][quote]
        total = sum(float(p) * float(q) for p, q, _ in levels)
        factor = usd_total / total
        for level in levels:
            level[1] = f"{float(level[1]) * factor:.8f}"


def create_gap(s, target_bp):
    """Moves the underlying price so that the 'token rich' gross gap equals target_bp.
    Gap = (average bid price / reference - 1) * 10,000, hence reference = average bid price / (1 + target / 10,000).
    """
    bid = avg_price(s["token"]["bids"], Q_REF_USD)
    ref = s["underlying"]["last_bars"][-1]["close"]
    factor = (bid / (1 + target_bp / 10_000)) / ref
    for b in s["underlying"]["last_bars"]:
        b["close"] = (
            b["close"] * factor
        )  # all bars: the price stays consistent from one bar to the next


# ---------- 4) The cases: (expected label, description, base ticker, function, argument) ----------
CASES = [
    (
        "STALE_DATA",
        "underlying bar aged by 10 min",
        "AAPL",
        age_bar,
        10,
    ),
    ("STALE_DATA", "book aged by 300 s", "TSLA", age_book, 300),
    (
        "LIQUIDITY",
        "book drained (0.4 x Q on each side)",
        "SPY",
        drain_book,
        0.4 * Q_REF_USD,
    ),
    (
        "LIQUIDITY",
        "book drained (0.4 x Q on each side)",
        "AAPL",
        drain_book,
        0.4 * Q_REF_USD,
    ),
    (
        "FEES",
        "token rich gross gap forced to +30 bp (net 10 bp = 20)",
        "AAPL",
        create_gap,
        30,
    ),
    (
        "FEES",
        "token rich gross gap forced to +30 bp (net 10 bp = 20)",
        "SPY",
        create_gap,
        30,
    ),
    (
        "FEES",
        "token rich gross gap forced to +30 bp (net 10 bp = 20)",
        "MSFT",
        create_gap,
        30,
    ),
    (
        "CANDIDATE",
        "token rich gross gap forced to +50 bp (net 10 bp = 40)",
        "TSLA",
        create_gap,
        50,
    ),
    (
        "CANDIDATE",
        "token rich gross gap forced to +50 bp (net 10 bp = 40)",
        "SPY",
        create_gap,
        50,
    ),
    (
        "CANDIDATE",
        "token rich gross gap forced to +50 bp (net 10 bp = 40)",
        "NVDA",
        create_gap,
        50,
    ),
]

# ---------- 5) Building ----------
csv_lines = []
with open("data/snapshots_synth.jsonl", "w", encoding="utf-8") as f:
    for k, (label, description, ticker, function, argument) in enumerate(
        CASES, start=1
    ):
        base_id = f"{BASE_RUN}_{ticker}"
        s = copy.deepcopy(
            real_ones[base_id]
        )  # deep copy: the real snapshot stays intact
        function(s, argument)
        sid = f"SYNTH-{k:02d}_{ticker}"  # NEUTRAL identifier: it must not reveal the label
        s["snapshot_id"] = sid
        s["synthetic"] = {"base": base_id, "transformation": description}
        f.write(json.dumps(s, ensure_ascii=False) + "\n")
        csv_lines.append(
            {
                "snapshot_id": sid,
                "label": label,
                "note": f"synthetic: {description} (base {base_id})",
            }
        )

with open("data/labels_synth.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["snapshot_id", "label", "note"])
    w.writeheader()
    w.writerows(csv_lines)

for l in csv_lines:
    print(l["snapshot_id"], l["label"], "|", l["note"])
print(len(csv_lines), "synthetic snapshots written")
