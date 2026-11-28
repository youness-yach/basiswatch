# essai.py : branche TES fonctions sur un vrai snapshot (jetable, ne fait pas partie du projet)
import json
from calc import prix_moyen_pour_taille, ecart_brut_bp, ecart_net_bp

with open("data/snapshots.jsonl", encoding="utf-8") as f:
    snapshots = [
        json.loads(ligne) for ligne in f
    ]  # une ligne JSON = un dictionnaire Python

snap = snapshots[4]  # ligne 1 = index 0 : AAPL, premier passage
asks = snap["token"]["asks"]  # liste de niveaux [prix, volume, ts]
bids = snap["token"]["bids"]
barres = snap["underlying"]["dernieres_barres"]
if not barres:  # snapshot sans sous-jacent (lignes 6, 11 à 15) : pas de calcul
    print("donnée manquante")
    raise SystemExit
ref = barres[-1]["close"]  # dernier close du sous-jacent : 344.87

q = 1000  # taille de référence en dollars
prix_ask = prix_moyen_pour_taille(asks, q)
prix_bid = prix_moyen_pour_taille(bids, q)
net_sens_buy = ecart_net_bp("token_bon_marche", prix_ask, ref, 10)
net_sens_sell = ecart_net_bp("token_cher", prix_bid, ref, 10)
prix_token = (prix_ask + prix_bid) / 2  # ta décision : milieu des prix moyens
print(prix_ask, prix_bid, prix_token)
print(net_sens_buy, net_sens_sell)
print(ecart_brut_bp(prix_token, ref))

# pour chaque snapshot AVEC sous-jacent : brut du milieu, puis net des deux sens à 10 et 80 bp
for snap in snapshots:
    barres = snap["underlying"]["dernieres_barres"]
    if not barres:
        continue  # donnée manquante : on saute
    sous_jacent = barres[-1]["close"]
    prix_ask = prix_moyen_pour_taille(snap["token"]["asks"], 1000)
    prix_bid = prix_moyen_pour_taille(snap["token"]["bids"], 1000)
    if prix_ask is None or prix_bid is None:
        continue
    for frais in (10, 80):
        net_cher = ecart_net_bp("token_cher", prix_bid, sous_jacent, frais)
        net_bon = ecart_net_bp("token_bon_marche", prix_ask, sous_jacent, frais)
        print(
            snap["run_id"], snap["ticker"], frais, round(net_cher, 1), round(net_bon, 1)
        )
