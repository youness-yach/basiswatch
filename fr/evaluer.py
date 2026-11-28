# evaluer.py : fait tourner l'agent ET les règles en code sur tous les snapshots étiquetés, puis calcule les mesures.
# Usage :  python evaluer.py base            -> lance (reprend là où il s'est arrêté) puis affiche le rapport
#          python evaluer.py base --rapport  -> affiche seulement le rapport (aucun appel API)
# Chaque run est identifié par un nom (ex. "base", "effort_low", "sonnet") : data/eval_<nom>.jsonl, une ligne par snapshot.
import csv
import json
import os
import sys
import time
from collections import defaultdict

from agent import lancer_agent
from regles import regles_seules
from config import MODELE, EFFORT

JEUX = {"reel": "data/etiquettes.csv", "synth": "data/etiquettes_synth.csv"}

# SEUILS FIXÉS LE 24 NOVEMBRE 2026, AVANT TOUTE MESURE. Ne pas modifier après avoir vu les résultats.
SEUIL_EXACTITUDE = 0.90  # exactitude de l'agent, au moins
SEUIL_INVALIDE = 0.05  # part de json_invalide, au plus
SEUIL_REPETITION = 0.05  # part de repetition, au plus
SEUIL_COUT = 0.002  # coût moyen par snapshot en dollars, au plus


def lire_etiquettes(chemin):
    if not os.path.exists(chemin):
        return []
    with open(chemin, encoding="utf-8", newline="") as f:
        return [
            l for l in csv.DictReader(f) if l["etiquette"].strip()
        ]  # les lignes sans étiquette sont ignorées


def fichier_run(nom):
    return f"data/eval_{nom}.jsonl"


def lancer(nom):
    chemin = fichier_run(nom)
    faits = set()  # snapshots déjà évalués dans ce run : on ne les repaie pas
    if os.path.exists(chemin):
        faits = {
            json.loads(l)["snapshot_id"]
            for l in open(chemin, encoding="utf-8")
            if l.strip()
        }
    with open(
        chemin, "a", encoding="utf-8"
    ) as f:  # "a" : on ajoute, un arrêt en cours de route ne perd rien
        for jeu, fichier in JEUX.items():
            for ligne in lire_etiquettes(fichier):
                sid = ligne["snapshot_id"]
                if sid in faits:
                    continue
                debut = (
                    time.perf_counter()
                )  # chronomètre : la latence est une mesure du rapport
                r = lancer_agent(sid)
                duree = time.perf_counter() - debut
                objet = r["objet"]
                resultat = {
                    "run": nom,
                    "modele": MODELE,
                    "jeu": jeu,
                    "snapshot_id": sid,
                    "attendu": ligne["etiquette"].strip(),
                    "agent": objet["etiquette"] if objet else None,
                    "escalade": objet["escalade"] if objet else None,
                    "regles": regles_seules(sid)["etiquette"],
                    "arret": r["arret"],
                    "valide_du_premier_coup": r["valide_du_premier_coup"],
                    "cout_usd": r["cout_usd"],
                    "tokens": r["tokens"],
                    "effort": EFFORT,
                    "duree_s": round(duree, 1),
                }
                f.write(json.dumps(resultat, ensure_ascii=False) + "\n")
                f.flush()  # écrit tout de suite sur le disque
                print(
                    jeu,
                    sid,
                    "attendu",
                    resultat["attendu"],
                    "| agent",
                    resultat["agent"],
                    "| règles",
                    resultat["regles"],
                    "|",
                    r["arret"],
                )


def part(n, total):
    return f"{n}/{total} = {100 * n / total:.1f} %" if total else "n/a"


def rapport(nom):
    lignes = [
        json.loads(l) for l in open(fichier_run(nom), encoding="utf-8") if l.strip()
    ]
    for jeu in JEUX:
        L = [x for x in lignes if x["jeu"] == jeu]
        if not L:
            continue
        n = len(L)
        ok_agent = sum(x["agent"] == x["attendu"] for x in L)
        ok_regles = sum(x["regles"] == x["attendu"] for x in L)
        invalide = sum(x["arret"] == "json_invalide" for x in L)
        repet = sum(x["arret"] == "repetition" for x in L)
        autres = [
            x["arret"]
            for x in L
            if x["arret"] not in ("final", "json_invalide", "repetition")
        ]
        repares = sum(x["valide_du_premier_coup"] is False for x in L)
        escalades = sum(bool(x["escalade"]) for x in L)
        cout = sum(x["cout_usd"] for x in L)
        durees = [
            x["duree_s"] for x in L if "duree_s" in x
        ]  # les anciens runs (base, base2) n'ont pas de durée
        if durees:
            print(f"durée moyenne     : {sum(durees) / len(durees):.1f} s par snapshot")
        print(f"\n=== {nom} | jeu {jeu} | {n} snapshots | modèle {L[0]['modele']} ===")
        print(
            "exactitude agent  :",
            part(ok_agent, n),
            "(seuil",
            f"{SEUIL_EXACTITUDE:.0%})",
            "OK" if ok_agent / n >= SEUIL_EXACTITUDE else "SOUS LE SEUIL",
        )
        print("exactitude règles :", part(ok_regles, n))
        print(
            "json invalide     :",
            part(invalide, n),
            "(seuil",
            f"{SEUIL_INVALIDE:.0%})",
            "OK" if invalide / n <= SEUIL_INVALIDE else "AU-DESSUS",
        )
        print(
            "répétition        :",
            part(repet, n),
            "(seuil",
            f"{SEUIL_REPETITION:.0%})",
            "OK" if repet / n <= SEUIL_REPETITION else "AU-DESSUS",
        )
        print(
            "autres arrêts     :",
            autres if autres else "aucun",
            "| réparations nécessaires :",
            repares,
        )
        print("escalade          :", part(escalades, n))
        print(
            f"coût moyen        : {cout / n:.6f} $ (seuil {SEUIL_COUT} $)",
            "OK" if cout / n <= SEUIL_COUT else "AU-DESSUS",
            f"| total {cout:.4f} $",
        )
        par = defaultdict(
            lambda: [0, 0, 0]
        )  # étiquette attendue -> [effectif, agent juste, règles justes]
        for x in L:
            p = par[x["attendu"]]
            p[0] += 1
            p[1] += x["agent"] == x["attendu"]
            p[2] += x["regles"] == x["attendu"]
        print("par étiquette attendue (effectif | agent juste | règles justes) :")
        for et, (e, a, r) in sorted(par.items()):
            print(f"  {et:15s} {e:3d} | {a:3d} | {r:3d}")
        erreurs = [x for x in L if x["agent"] != x["attendu"]]
        if erreurs:
            print("erreurs de l'agent :")
            for x in erreurs:
                print(
                    "  ",
                    x["snapshot_id"],
                    "attendu",
                    x["attendu"],
                    "| agent",
                    x["agent"],
                    "| arrêt",
                    x["arret"],
                )


if __name__ == "__main__":
    nom = sys.argv[1]
    if "--rapport" not in sys.argv:
        lancer(nom)
    rapport(nom)
