# explore.py · B1.2 : regarder les réponses BRUTES avant d'écrire autre chose.
# Lecture seule, données publiques, aucune clé API, aucun compte, aucune exécution.

import json
import time
from datetime import datetime, timezone

import requests
import yfinance as yf

KRAKEN = (
    "https://api.kraken.com/0/public"  # endpoints publics : aucune authentification
)
CLASSE = "tokenized_asset"  # sans ce paramètre, Kraken cherche des paires crypto et ne trouve pas AAPLx
COUNT = 10  # niveaux demandés par côté du carnet ; essaie ensuite 100

# ---------- 1. Quelles paires tokenisées existent ? ----------
# On ne devine pas les noms de paires : on les demande à Kraken.
r = requests.get(f"{KRAKEN}/AssetPairs", params={"aclass_base": CLASSE}, timeout=10)
r.raise_for_status()  # lève une erreur si le serveur répond 4xx ou 5xx
reponse = r.json()
print(
    "erreurs :", reponse["error"]
)  # Kraken met ses erreurs ici, même avec un HTTP 200
paires = reponse["result"]
print("nombre de paires tokenisées :", len(paires))

# Une entrée complète, pour voir la structure et les noms de champs.
premiere_cle = list(paires.keys())[0]
print("exemple :", premiere_cle)
print(json.dumps(paires[premiere_cle], indent=2)[:1200])

# Les paires qui nous intéressent : AAPL ici ; ajoute NVDA, TSLA, MSFT, SPY ensuite.
for cle, infos in paires.items():
    if "AAPL" in cle or "AAPL" in str(infos.get("altname", "")):
        print(
            "AAPL ->",
            cle,
            "| altname:",
            infos.get("altname"),
            "| wsname:",
            infos.get("wsname"),
        )

# ---------- 2. Ticker et carnet du token ----------
PAIRE = "AAPLx/USD"  # CORRIGE-LE d'après ce que la section 1 vient d'afficher

time.sleep(1)  # un appel par seconde environ : politesse envers l'API publique
t = requests.get(
    f"{KRAKEN}/Ticker", params={"pair": PAIRE, "asset_class": CLASSE}, timeout=10
).json()
print("Ticker, erreurs :", t["error"])
print(json.dumps(t["result"], indent=2)[:1500])  # a = ask, b = bid, c = dernier échange

time.sleep(1)
d = requests.get(
    f"{KRAKEN}/Depth",
    params={"pair": PAIRE, "count": COUNT, "asset_class": CLASSE},
    timeout=10,
).json()
print("Depth, erreurs :", d["error"])

# Le carnet est rangé sous une clé qui n'est pas forcément le nom demandé :
# on LIT la clé au lieu de la supposer (A5 : on ne fait pas confiance à une hypothèse).
cle_carnet = list(d["result"].keys())[0]
carnet = d["result"][cle_carnet]
print("clé du carnet :", cle_carnet)
print(
    "meilleur ask :", carnet["asks"][0]
)  # [prix, volume, timestamp] ; strings pour prix et volume
print("meilleur bid :", carnet["bids"][0])
print("asks croissants ?", float(carnet["asks"][0][0]) <= float(carnet["asks"][-1][0]))
print(
    "bids décroissants ?", float(carnet["bids"][0][0]) >= float(carnet["bids"][-1][0])
)

# Estimation de taille (PAS une mesure) : voir « tokens » plus haut.
texte = json.dumps(d["result"])
print("caractères :", len(texte), "| tokens estimés ≈", round(len(texte) / 3.5))

# Nombre de niveaux réellement reçus de chaque côté (ne pas deviner : compter).
print("niveaux asks :", len(carnet["asks"]), "| niveaux bids :", len(carnet["bids"]))

for prix, volume, ts in carnet["asks"]:
    # Valeur du niveau en dollars = prix × volume. ts = heure Unix en secondes (UTC).
    print(
        "ASK",
        prix,
        volume,
        "≈",
        round(float(prix) * float(volume), 2),
        "$",
        datetime.fromtimestamp(ts, timezone.utc).strftime("%H:%M:%S"),
        "UTC",
    )

print("niveaux bids :", len(carnet["bids"]), "| niveaux asks :", len(carnet["asks"]))

for prix, volume, ts in carnet["bids"]:
    # Valeur du niveau en dollars = prix × volume. ts = heure Unix en secondes (UTC).
    print(
        "BID",
        prix,
        volume,
        "≈",
        round(float(prix) * float(volume), 2),
        "$",
        datetime.fromtimestamp(ts, timezone.utc).strftime("%H:%M:%S"),
        "UTC",
    )


# ---------- 3. Le sous-jacent (marché américain) ----------
# On prend des barres d'1 minute, y compris pré-ouverture et après-clôture : ainsi chaque
# prix arrive AVEC son heure, ce qui permet de juger s'il est périmé (DONNEE_PERIMEE).
barres = yf.Ticker("AAPL").history(period="5d", interval="1m", prepost=True)
print(barres.tail(3))  # index = heure (fuseau américain)
dernier = barres.iloc[-1]
print("dernier prix :", dernier["Close"], "| barre de :", barres.index[-1])
age = datetime.now(timezone.utc) - barres.index[-1].to_pydatetime()
print("âge de la dernière barre :", age)

# Le statut de tes cinq paires
for cle, infos in paires.items():
    if infos.get("wsname") in (
        "AAPLx/USD",
        "NVDAx/USD",
        "TSLAx/USD",
        "SPYx/USD",
        "MSFTx/USD",
    ):
        print(infos["wsname"], "| status :", infos.get("status"), "| clé :", cle)
