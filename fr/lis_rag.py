# lis_rag.py : pour les 60 derniers runs (le run `rag`) : requêtes envoyées à l'outil, contexte, sources, réparations
import json

with open("data/traces.jsonl", encoding="utf-8") as f:
    runs = [json.loads(l) for l in f][
        -60:
    ]  # les 60 dernières lignes = le dernier run complet

appels = 0
for r in runs:
    requetes = [
        t["arguments"].get("query")
        for e in r["trace"]
        for t in e["outils"]
        if t["nom"] == "search_issuer_terms"
    ]
    if requetes:
        appels += 1
        o = r["objet"] or {}
        print(r["snapshot_id"], "|", o.get("etiquette"), "| requêtes :", requetes)
        print("   contexte :", o.get("contexte_emetteur"))
        print("   sources  :", o.get("sources_docs"))
print(f"\n{appels} snapshots sur {len(runs)} ont appelé l'outil\n")

# L'erreur montrée au modèle est dans la trace (erreur_corrigee), pas dans erreur_validation
for r in runs:
    for e in r["trace"]:
        if e.get("iteration") == "reparation":
            print("RÉPARATION", r["snapshot_id"], "|", e["erreur_corrigee"])
