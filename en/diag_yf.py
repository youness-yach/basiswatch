# diag_yf.py: who fails, and when?   Run: python diag_yf.py
import time, warnings
import yfinance as yf

warnings.filterwarnings(
    "ignore"
)  # hides the Pandas4Warning (noise with no effect on the data)
order = ["MSFT", "SPY", "TSLA", "NVDA", "AAPL"]  # REVERSE order of collect.py
for ticker in order:
    for attempt in (1, 2, 3):
        begin = time.time()
        n = len(yf.Ticker(ticker).history(period="5d", interval="1m", prepost=True))
        print(ticker, "attempt", attempt, "bars:", n, f"{time.time() - begin:.1f}s")
        if n > 0:
            break
        time.sleep(5)
