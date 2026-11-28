# init_etiquettes.py : crée ou complète data/etiquettes.csv (une ligne par snapshot) et affiche l'état de l'étiquetage.
# Il N'ÉCRASE JAMAIS tes étiquettes : il ajoute seulement les snapshots qui manquent. Relance-le après chaque nouvelle collecte.
# Avant de le lancer : enregistre et ferme etiquettes.csv dans l'éditeur (sinon tes modifications non enregistrées seraient perdues).
import csv
import json
import os
from collections import Counter

FICHIER = "data/etiquettes.csv"
# Les 7 étiquettes que tu peux attribuer à la main. EVENEMENT_TITRE est exclue : les événements ne sont pas collectés.
VALIDES = {
    "NON_CLASSABLE",
    "MARCHE_FERME",
    "DONNEE_PERIMEE",
    "LIQUIDITE",
    "PAS_D_ECART",
    "FRAIS",
    "CANDIDAT",
}

# 1) tous les identifiants présents dans les snapshots
ids = [
    json.loads(l)["snapshot_id"]
    for l in open("data/snapshots.jsonl", encoding="utf-8")
    if l.strip()
]

# 2) les lignes déjà dans le CSV (avec tes étiquettes)
lignes = []
if os.path.exists(FICHIER):
    with open(FICHIER, encoding="utf-8", newline="") as f:
        lignes = list(csv.DictReader(f))
deja = {l["snapshot_id"] for l in lignes}

# 3) on ajoute en fin de fichier les snapshots qui n'y sont pas encore, étiquette vide
for sid in ids:
    if sid not in deja:
        lignes.append({"snapshot_id": sid, "etiquette": "", "note": ""})
        deja.add(sid)

with open(FICHIER, "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["snapshot_id", "etiquette", "note"])
    w.writeheader()
    w.writerows(lignes)

# 4) rapport : à compléter, fautes d'orthographe, répartition par étiquette
vides = [l["snapshot_id"] for l in lignes if not l["etiquette"].strip()]
invalides = [
    (l["snapshot_id"], l["etiquette"])
    for l in lignes
    if l["etiquette"].strip() and l["etiquette"].strip() not in VALIDES
]
print(
    f"{len(lignes)} snapshots | {len(lignes) - len(vides)} étiquetés | {len(vides)} à faire"
)
for sid, e in invalides:
    print("ÉTIQUETTE INVALIDE :", sid, "->", repr(e))
print(
    "répartition :",
    dict(
        Counter(
            l["etiquette"].strip() for l in lignes if l["etiquette"].strip() in VALIDES
        )
    ),
)
