# lags.py : mesure les décalages réels de data/snapshots.jsonl pour fixer les seuils (A4/A6).
# Lecture seule. Lancer : python lags.py
import json
from outils import get_market_status, get_underlying_quote, get_token_book, FICHIER

with open(FICHIER, encoding="utf-8") as f:
    snaps = [json.loads(ligne) for ligne in f]

print(f"{'snapshot_id':28} {'session':13} {'age_barre_min':>13} {'age_carnet':>13}")
for snap in snaps:
    sid = snap["snapshot_id"]
    session = get_market_status(sid)["session"]
    age = get_underlying_quote(sid).get(
        "age_barre_min"
    )  # .get : None si statut "absent"
    age_txt = "-" if age is None else f"{age:.1f}"
    age_carnet = get_token_book(sid, 1000)["age_maj_max_s"]
    print(f"{sid:28} {session:13} {age_txt:>13} {age_carnet:>13}")
