# run.py : UNE commande, de la collecte au rapport.
#   python run.py                       collecte (5 tickers), classe, critique, valide si besoin, écrit le rapport
#   python run.py --rejouer             sans collecte : rejoue le dernier lot de snapshots enregistré (le modèle a besoin du réseau)
#   python run.py --snapshot SYNTH-09_SPY   un ou plusieurs snapshot_id précis (réels ou synthétiques)
#   python run.py --mode boucle         la boucle d'agent au lieu de l'enchaînement fixe (défaut : fixe)
#   python run.py --note "texte"        description du rapport (sinon générée)
# À lancer depuis le dossier basiswatch/ (chemins relatifs), clé ANTHROPIC_API_KEY définie.
import argparse
import json
import os
import subprocess
import sys
import time
import uuid

from langgraph.types import Command

import graphe
from rapport_txt import ecrire_rapport

FICHIER_SNAPSHOTS = "data/snapshots.jsonl"


def lire_ids():
    with open(FICHIER_SNAPSHOTS, encoding="utf-8") as f:
        return [json.loads(l)["snapshot_id"] for l in f if l.strip()]


def collecter():
    # collect.py est un script à plat : on le lance comme un programme séparé, sans le modifier.
    # Les lignes qu'il ajoute à snapshots.jsonl sont les snapshots du jour.
    avant = lire_ids()
    r = subprocess.run([sys.executable, "collect.py"])
    if r.returncode != 0:
        sys.exit("collect.py a échoué : rien n'a été classé.")
    nouveaux = lire_ids()[len(avant) :]
    if not nouveaux:
        sys.exit("collect.py n'a ajouté aucun snapshot : rien à classer.")
    return nouveaux


def derniers_ids():
    # le dernier lot = tous les snapshots qui ont le même préfixe horodaté que la dernière ligne
    ids = lire_ids()
    lot = ids[-1].rsplit("_", 1)[0]
    return [i for i in ids if i.startswith(lot + "_")]


def demander(p):
    # p = ce que le nœud validation_humaine a passé à interrupt()
    print("\n--- VALIDATION HUMAINE ---")
    print(
        p["snapshot_id"],
        "| agent :",
        p["etiquette_agent"],
        "| règles :",
        p["etiquette_regles"],
    )
    print("critique :", p["critique"])
    print("justification :", p["justification"])
    print("chiffres cités :", p["chiffres_cites"])
    if p.get("contexte_emetteur"):
        print("contexte :", p["contexte_emetteur"])
    while True:
        rep = input("valider ou rejeter ? ").strip().lower()
        if rep in ("valider", "rejeter"):  # les deux valeurs que le graphe attend
            return rep


def traiter(sid):
    cfg = {
        "configurable": {"thread_id": uuid.uuid4().hex}
    }  # un thread neuf par cas (comme test_graphe.py)
    duree = 0.0  # temps machine seulement : l'attente de l'humain n'est pas comptée
    debut = time.time()
    s = graphe.app.invoke({"snapshot_id": sid}, cfg)
    duree += time.time() - debut
    if "__interrupt__" in s:  # le graphe attend un humain
        inter = s["__interrupt__"][0]
        reponse = demander(
            getattr(inter, "value", inter)
        )  # l'humain réfléchit ici : pas compté
        debut = time.time()
        s = graphe.app.invoke(Command(resume=reponse), cfg)
        duree += time.time() - debut
    s["duree_s"] = round(duree, 1)
    return s


def main():
    p = argparse.ArgumentParser(
        description="BasisWatch : de la collecte au rapport, en une commande"
    )
    p.add_argument(
        "--rejouer",
        action="store_true",
        help="sans collecte : rejoue le dernier lot enregistré",
    )
    p.add_argument("--snapshot", nargs="+", help="un ou plusieurs snapshot_id précis")
    p.add_argument("--mode", choices=["fixe", "boucle"], default="fixe")
    p.add_argument("--note", help="description du rapport (sinon générée)")
    a = p.parse_args()

    if a.mode == "fixe":
        os.environ["VARIANTE"] = "fixe"  # lu par agent.py à chaque appel
    else:
        os.environ.pop("VARIANTE", None)

    if a.snapshot:
        ids = a.snapshot
    elif a.rejouer:
        ids = derniers_ids()
    else:
        ids = collecter()

    print(f"{len(ids)} snapshot(s) à traiter, mode {a.mode}")
    resultats = []
    for sid in ids:
        s = traiter(sid)
        o = s.get("objet") or {}
        print(
            sid,
            "|",
            o.get("etiquette"),
            "| règles",
            s.get("etiquette_regles"),
            "|",
            s.get("origine"),
            "|",
            s.get("arret"),
        )
        resultats.append(s)

    print("\nRapport écrit :", ecrire_rapport(resultats, a.mode, a.note))


if __name__ == "__main__":
    main()
