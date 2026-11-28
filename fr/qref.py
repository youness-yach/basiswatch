# qref.py : quelle part des carnets absorbe chaque taille ?
import json
from calc import prix_moyen_pour_taille, spread_bp

with open("data/snapshots.jsonl", encoding="utf-8") as f:
    snapshots = [json.loads(l) for l in f]

for snap in snapshots:
    asks, bids = snap["token"]["asks"], snap["token"]["bids"]
    ligne = [snap["run_id"], snap["ticker"]]
    for q in (100, 500, 1000, 5000, 10000):  # à toi : ajoute 500, 5000, 10000
        a = prix_moyen_pour_taille(asks, q)
        b = prix_moyen_pour_taille(bids, q)
        c = spread_bp(a, b)
        ligne.append((q, a, b, c))  # exécutable des deux côtés ?
    print(ligne)
