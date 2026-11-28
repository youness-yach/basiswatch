# bruit.py : variation du sous-jacent entre les deux dernières barres, en bp.
# Sert à vérifier que MARGE_CANDIDAT_BP = 15 dépasse le bruit d'une minute.
import json
from outils import get_market_status, FICHIER

with open(FICHIER, encoding="utf-8") as f:
    snaps = [json.loads(ligne) for ligne in f]

for snap in snaps:
    sid = snap["snapshot_id"]
    barres = snap["underlying"]["dernieres_barres"]
    if len(barres) < 2:
        continue  # pas assez de barres : on saute
    if not get_market_status(sid)["marche_us_ouvert"]:
        continue  # marché fermé : barres figées, bruit sans intérêt
    # À TOI : écris la variation en bp entre barres[-1]["close"] et barres[-2]["close"]
    # (formule : valeur absolue de (dernier / avant-dernier - 1) * 10 000)
    variation_bp = abs(barres[-1]["close"] / barres[-2]["close"] - 1) * 10000
    print(f"{sid:28} {variation_bp:6.1f}")
