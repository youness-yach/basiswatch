# test_yf.py: run with  python test_yf.py
import sys, yfinance as yf

print(sys.executable)  # the path must end with basiswatch/.venv/bin/python
print(yf.__version__)
print(len(yf.Ticker("AAPL").history(period="5d", interval="1m", prepost=True)))
