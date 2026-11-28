# lis_cout.py : lit la DERNIÈRE ligne de data/traces.jsonl et détaille tokens et coût par itération
import json
from config import PRIX_ENTREE, PRIX_SORTIE  # en $ par million de tokens

lignes = open("data/traces.jsonl", encoding="utf-8").read().splitlines()
run = json.loads(lignes[-1])  # la dernière ligne = le dernier run

tot_e = tot_s = 0
for it in run["trace"]:
    print(it["iteration"], "entrée :", it["entree"], "sortie :", it["sortie"])
    tot_e += it["entree"]  # cumul des tokens d'entrée
    tot_s += it["sortie"]  # cumul des tokens de sortie

# À TOI : calcule cout_entree et cout_sortie en $ (tokens × prix / 1 000 000),
cout_entree = tot_e * PRIX_ENTREE / 1000000
cout_sortie = tot_s * PRIX_SORTIE / 1000000
print("cout entre: ", cout_entree, ", cout sortie: ", cout_sortie)
# affiche la part de chacun dans le coût total (en %), et vérifie que la somme égale run["cout_usd"].
cout_total = cout_entree + cout_sortie
pct_entree = (cout_entree / cout_total) * 100
pct_sortie = (cout_sortie / cout_total) * 100
print("pct du total: entre: ", pct_entree, ", sortie: ", pct_sortie)
