# collect.py · B1.3 : un passage = un snapshot par ticker, ajouté à data/snapshots.jsonl
# JSONL = une ligne JSON par enregistrement. Mode "a" (append) : on n'efface ni ne réécrit
# jamais une ligne déjà écrite, ce qui rend le fichier utilisable comme trace d'audit (A6).

import json
import time
from datetime import datetime, timezone

import warnings

warnings.filterwarnings(
    "ignore", message=".*inplace.*"
)  # dépréciations internes à yfinance, sans effet sur les données

import requests
import yfinance as yf

KRAKEN = "https://api.kraken.com/0/public"
CLASSE = "tokenized_asset"
FICHIER = "data/snapshots.jsonl"
NB_NIVEAUX = (
    25  # niveaux demandés par côté : de quoi parcourir des tailles réalistes (B1.4)
)

# Configuration (pas de la donnée collectée) : ticker du sous-jacent -> paire Kraken.
SUIVIS = {
    "AAPL": "AAPLx/USD",
    "NVDA": "NVDAx/USD",
    "TSLA": "TSLAx/USD",
    "SPY": "SPYx/USD",
    "MSFT": "MSFTx/USD",  # titre témoin : 24/5, donc post_only le week-end
}

run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")  # identifiant du passage
print("passage :", run_id)

# 0. Échauffement yfinance : les premiers appels d'un processus échouent (diag_yf.py, 22/11).
#    Au plus 8 essais, AVANT les carnets Kraken, pour que carnet et barres restent proches dans le temps.
echauffe = False
for essai in range(8):
    if len(yf.Ticker("SPY").history(period="5d", interval="1m", prepost=True)) > 0:
        echauffe = True
        break
    time.sleep(5)
print(
    "échauffement yfinance :",
    "ok" if echauffe else "échec",
    "après",
    essai + 1,
    "essai(s)",
)

# ---------- Métadonnées des paires : un seul appel par passage ----------
paires = {}
erreur_paires = None
try:
    r = requests.get(f"{KRAKEN}/AssetPairs", params={"aclass_base": CLASSE}, timeout=10)
    r.raise_for_status()
    reponse = r.json()
    if reponse["error"]:
        erreur_paires = str(reponse["error"])
    else:
        paires = reponse["result"]
except Exception as e:  # un échec ne doit pas arrêter le passage (A3)
    erreur_paires = str(e)

# ---------- Un snapshot par ticker ----------
for ticker, paire in SUIVIS.items():
    erreurs = []
    if erreur_paires:
        erreurs.append({"etape": "asset_pairs", "message": erreur_paires})

    # 1. Statut et paramètres de la paire, lus dans ce qu'on a déjà téléchargé.
    meta = None
    for infos in paires.values():
        if infos.get("wsname") == paire:
            meta = {
                "pair_status": infos.get("status"),
                "tick_size": infos.get("tick_size"),
                "ordermin": infos.get("ordermin"),
                "costmin": infos.get("costmin"),
            }
            break

    # 2. Carnet du token : niveaux BRUTS, heure de l'appel notée juste avant.
    asks, bids, depth_at = [], [], datetime.now(timezone.utc).isoformat()
    time.sleep(1)  # ~1 appel par seconde sur l'API publique
    try:
        r = requests.get(
            f"{KRAKEN}/Depth",
            params={"pair": paire, "count": NB_NIVEAUX, "asset_class": CLASSE},
            timeout=10,
        )
        r.raise_for_status()
        d = r.json()
        if d["error"]:
            erreurs.append({"etape": "depth", "message": str(d["error"])})
        else:
            carnet = d["result"][list(d["result"].keys())[0]]
            asks, bids = carnet["asks"], carnet["bids"]
    except Exception as e:
        erreurs.append({"etape": "depth", "message": str(e)})

        # 3. Sous-jacent : au plus 2 essais (jamais une boucle sans fin, A3), on note combien il en a fallu.
    barres, tentatives = None, 0
    yf_at = datetime.now(timezone.utc).isoformat()
    for essai in range(2):
        tentatives += 1
        try:
            barres = yf.Ticker(ticker).history(period="5d", interval="1m", prepost=True)
            if not barres.empty:
                break  # succès : on arrête de réessayer
        except Exception as e:
            erreurs.append({"etape": "sous_jacent", "message": str(e)})
        time.sleep(3)  # courte attente avant le 2e essai

    barres_recentes, derniere_avec_volume = [], None
    if barres is None or barres.empty:
        erreurs.append(
            {
                "etape": "sous_jacent",
                "message": f"aucune barre après {tentatives} essais",
            }
        )
    else:
        for heure, ligne in barres.tail(5).iterrows():
            barres_recentes.append(
                {
                    "heure_utc": heure.tz_convert("UTC").isoformat(),
                    "close": float(ligne["Close"]),
                    "volume": int(ligne["Volume"]),
                }
            )
        echangees = barres[barres["Volume"] > 0]
        if len(echangees) > 0:
            derniere_avec_volume = echangees.index[-1].tz_convert("UTC").isoformat()

    # 4. Le snapshot : observations seulement, rien de calculé.
    snapshot = {
        "schema_version": 1,
        "run_id": run_id,
        "snapshot_id": f"{run_id}_{ticker}",
        "ticker": ticker,
        "token_pair": paire,
        "collected_at_utc": run_id,
        "token": {
            "meta": meta,
            "depth_call_at_utc": depth_at,
            "asks": asks,
            "bids": bids,
        },
        "underlying": {
            "source": "yfinance",
            "source_version": yf.__version__,
            "params": {"period": "5d", "interval": "1m", "prepost": True},
            "call_at_utc": yf_at,
            "dernieres_barres": barres_recentes,
            "derniere_barre_avec_volume_utc": derniere_avec_volume,
            "tentatives": tentatives,
        },
        "erreurs": erreurs,
    }
    with open(FICHIER, "a", encoding="utf-8") as f:
        f.write(json.dumps(snapshot) + "\n")  # une ligne = un snapshot
    print(ticker, "| niveaux:", len(asks), len(bids), "| erreurs:", len(erreurs))
