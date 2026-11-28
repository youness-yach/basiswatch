# lis_trace.py : affiche, pour les 3 dernières exécutions, les outils appelés à chaque itération.
import json

with open("data/traces.jsonl", encoding="utf-8") as f:
    lignes = f.readlines()

for ligne in lignes[-3:]:
    r = json.loads(ligne)
    print(r["snapshot_id"], r["arret"])
    for e in r["trace"]:
        print(
            "  itération",
            e["iteration"],
            [(o["nom"], o.get("repetition", False)) for o in e["outils"]],
        )
