# agent_plan.py : variante « planificateur / exécuteur / rédacteur » (B5, optionnelle),
# pour comparer avec la boucle de agent.py sur les mêmes 60 snapshots.
# 1) un appel planifie les outils SANS voir les données ; 2) le CODE les exécute ;
# 3) un second appel, sans outil, rédige le JSON à partir de TOUS les résultats.
# Pas de boucle : pas de répétition possible, mais pas d'arrêt anticipé ni de réaction à une erreur d'outil.
import json
import time

from agent import client
from config import MODELE, EFFORT, PRIX_ENTREE, PRIX_SORTIE, MAX_TOKENS_REPONSE
from executer import executer_outil
from prompt import SYSTEM_PROMPT
from schema import valider, retirer_balises
from tools_def import TOOLS

import os

SYSTEME_PLAN = (
    "Tu planifies l'analyse d'un snapshot de marché (xStocks Kraken contre action sous-jacente). "
    "Tu ne vois pas les données : tu choisis seulement quels outils exécuter, dans quel ordre.\n"
    "Outils disponibles :\n"
    + "\n".join(f"- {t['name']} : {t['description']}" for t in TOOLS)
    + '\nRéponds uniquement par un objet JSON : {"outils": ["nom", ...]}.'
)

SYSTEME_REDACTION = (
    SYSTEM_PROMPT
    + "\n\nLes résultats de tous les outils te sont fournis dans le message : "
    "n'appelle aucun outil, rédige directement le JSON final."
)


def cout(usage):
    return (
        usage.input_tokens * PRIX_ENTREE + usage.output_tokens * PRIX_SORTIE
    ) / 1_000_000


def planifier(snapshot_id):
    rep = client.messages.create(
        model=MODELE,
        max_tokens=MAX_TOKENS_REPONSE,
        system=SYSTEME_PLAN,
        messages=[{"role": "user", "content": f"snapshot_id : {snapshot_id}"}],
        output_config={"effort": EFFORT},
    )
    texte = "".join(b.text for b in rep.content if b.type == "text")
    try:
        outils = json.loads(retirer_balises(texte))["outils"]
    except Exception:
        outils = []
    noms_connus = {t["name"] for t in TOOLS}
    outils = list(
        dict.fromkeys(o for o in outils if o in noms_connus)
    )  # le code refuse un nom inventé, retire les doublons
    return outils, rep.usage  # dans planifier


def appeler(nom, snapshot_id):
    # HYPOTHÈSE 1 : même appel que dans agent.py (texte du résultat, indicateur d'erreur)
    texte, est_erreur = executer_outil(nom, {"snapshot_id": snapshot_id})
    return texte, est_erreur


def rediger(snapshot_id, resultats):
    contenu = f"snapshot_id : {snapshot_id}\nRésultats des outils :\n" + "\n".join(
        f"[{nom}] {texte}" for nom, texte in resultats
    )
    rep = client.messages.create(
        model=MODELE,
        max_tokens=MAX_TOKENS_REPONSE,
        system=SYSTEME_REDACTION,
        messages=[{"role": "user", "content": contenu}],
        output_config={"effort": EFFORT},
    )
    texte = "".join(b.text for b in rep.content if b.type == "text")
    return texte, rep.stop_reason, rep.usage  # dans rediger


def verifier(texte, snapshot_id):
    # valider renvoie un COUPLE (modèle Pydantic, erreur) : même convention que dans agent.py
    obj, erreur = valider(texte, snapshot_id)
    if erreur is None:
        return obj.model_dump(), None  # dict, comme l'objet de la boucle
    return None, erreur


def lancer_plan(snapshot_id):
    debut = time.time()
    if os.environ.get("VARIANTE") == "fixe":
        outils, cout_total, tokens = (
            [t["name"] for t in TOOLS],
            0.0,
            0,
        )  # pas de planificateur : le code choisit
    else:
        outils, usage_plan = planifier(snapshot_id)
        cout_total = cout(usage_plan)
        tokens = usage_plan.input_tokens + usage_plan.output_tokens
    res = {
        "arret": None,
        "objet": None,
        "reponse_initiale": None,
        "valide_du_premier_coup": False,
        "erreur_validation": None,
        "plan": outils,
        "iterations": 2,
    }
    resultats = []
    if not outils:
        res["arret"] = "plan_invalide"
    else:
        for nom in outils:
            texte, _ = appeler(nom, snapshot_id)
            resultats.append((nom, texte))
        texte, arret_llm, usage_red = rediger(snapshot_id, resultats)
        cout_total += cout(usage_red)
        tokens += usage_red.input_tokens + usage_red.output_tokens
        res["reponse_initiale"] = texte
        if arret_llm == "max_tokens":
            res["arret"] = "sortie_tronquee"
        else:
            objet, erreur = verifier(texte, snapshot_id)
            res.update(
                objet=objet,
                erreur_validation=erreur,
                valide_du_premier_coup=objet is not None,
                arret="final" if objet is not None else "json_invalide",
            )
    res["cout_usd"] = cout_total
    res["duree_s"] = time.time() - debut
    res["trace"] = [
        {"plan": outils, "resultats": {nom: texte for nom, texte in resultats}}
    ]
    res["tokens"] = tokens  # entrée + sortie, les deux appels
    res["snapshot_id"] = snapshot_id
    res["valide"] = res["objet"] is not None
    res["reponse"] = res["reponse_initiale"]
    with open("data/traces_plan.jsonl", "a") as f:
        f.write(
            json.dumps(
                {"snapshot_id": snapshot_id, **res}, ensure_ascii=False, default=str
            )
            + "\n"
        )
    return res
