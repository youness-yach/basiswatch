# compte_q.py : pour chaque taille Q, combien de carnets (hors MSFT) ont un aller-retour <= 10 bp ?
import json
from calc import prix_moyen_pour_taille, spread_bp

SEUIL_BP = 10  # fixé AVANT de regarder (règle de décision, A6)
with open("data/snapshots.jsonl", encoding="utf-8") as f:
    snapshots = [json.loads(ligne) for ligne in f]

for q in (100, 500, 1000, 5000, 10000):
    ok, total = 0, 0
    for snap in snapshots:
        if snap["ticker"] == "MSFT":  # carnet post_only le week-end : cas à part
            continue
        a = prix_moyen_pour_taille(snap["token"]["asks"], q)
        b = prix_moyen_pour_taille(snap["token"]["bids"], q)
        if a is None or b is None:
            continue  # taille non absorbée (dans les 25 niveaux) : on ne compte pas
        total += 1
        if spread_bp(a, b) <= SEUIL_BP:
            ok += 1
        elif q == 1000:
            print(
                "  échec à 1000 $ :",
                snap["ticker"],
                snap["run_id"],
                round(spread_bp(a, b), 1),
            )
    print(q, ok, "/", total)
