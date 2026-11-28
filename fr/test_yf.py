# test_yf.py : lancer avec  python test_yf.py
import sys, yfinance as yf

print(sys.executable)  # le chemin doit finir par basiswatch/.venv/bin/python
print(yf.__version__)
print(len(yf.Ticker("AAPL").history(period="5d", interval="1m", prepost=True)))
