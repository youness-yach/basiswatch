# lis_repetitions.py : pour chaque run arrêté sur "repetition", affiche les outils appelés à chaque itération.
import json

for ligne in open("data/traces.jsonl", encoding="utf-8"):
    r = json.loads(ligne)
    if r["arret"] != "repetition":
        continue
    print(r["snapshot_id"], "| itérations :", len(r["trace"]))
    for it in r["trace"]:
        # chaque outil est affiché avec "RÉPÉTÉ" si la boucle l'a refusé (mêmes outil et arguments qu'avant)
        outils = [
            (o["nom"], "RÉPÉTÉ" if o.get("repetition") else "ok")
            for o in it.get("outils", [])
        ]
        print(
            "  itération",
            it["iteration"],
            "|",
            it.get("stop_reason"),
            "|",
            it.get("blocs"),
            "|",
            outils,
        )
