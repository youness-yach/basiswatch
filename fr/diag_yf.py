# diag_yf.py : qui échoue, et quand ?   Lancer : python diag_yf.py
import time, warnings
import yfinance as yf

warnings.filterwarnings(
    "ignore"
)  # masque les Pandas4Warning (du bruit sans effet sur les données)
ordre = ["MSFT", "SPY", "TSLA", "NVDA", "AAPL"]  # ordre INVERSE de collect.py
for ticker in ordre:
    for essai in (1, 2, 3):
        debut = time.time()
        n = len(yf.Ticker(ticker).history(period="5d", interval="1m", prepost=True))
        print(ticker, "essai", essai, "barres:", n, f"{time.time() - debut:.1f}s")
        if n > 0:
            break
        time.sleep(5)
