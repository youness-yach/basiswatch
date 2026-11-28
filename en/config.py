import os

# config.py: agent parameters. Set BEFORE looking at the B4 results (A4, A6).
Q_REF_USD = (
    1000  # reference size, decided in B1 (rule: 80 % of books <= 10 bp)
)
FEE_SCENARIOS_BP = (10, 80)  # fee scenarios in bp: to be sourced and dated
BAR_THRESHOLD_MIN = 5  # market open: underlying bar older than this -> STALE_DATA
# (≈ 4x the max observed during open session: 1.3 min)
BOOK_THRESHOLD_S = (
    120  # market open: last book update older than this -> STALE_DATA
)
# (≈ 3.4x the max observed: 35 s, a quiet weekend)
CANDIDATE_MARGIN_BP = 25  # minimum net after fees for CANDIDATE
# (1-min noise: 8 to 22.5 bp in regular session; provisional)

MODEL = os.environ.get(
    "MODEL", "claude-haiku-5-5"
)  # can be changed from the terminal, without touching the code
PRICES = {  # $ per million tokens: (input, output)
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
}
PRICE_INPUT, PRICE_OUTPUT = PRICES[
    MODEL
]  # the price follows the model: otherwise Sonnet would be billed 20 times too low in the reports
MAX_ITERATIONS = 6
MAX_TOKENS_RUN = 20_000  # provisional: to be replaced by 2x the maximum observed after B2.6
MAX_TOKENS_RESPONSE = 1500

EFFORT = os.environ.get(
    "EFFORT", "low"
)  # default chosen after evaluation (section 6); "medium" or "high" via the environment variable
