# agent.py : la boucle. UN snapshot_id en entrée -> résultat + trace. A3 : boucle, état, arrêts.
import json

import anthropic
from dotenv import load_dotenv
from config import (
    MODELE,
    PRIX_ENTREE,
    PRIX_SORTIE,
    MAX_ITERATIONS,
    MAX_TOKENS_RUN,
    MAX_TOKENS_REPONSE,
    EFFORT,
)
from prompt import SYSTEM_PROMPT
from tools_def import TOOLS
from executer import executer_outil
from schema import valider

import os

load_dotenv(override=True)
client = anthropic.Anthropic()


def reparer(messages, texte_invalide, erreur):
    """UNE tentative de réparation (A6). Retourne (texte, usage). Aucun outil : on corrige la FORME, on ne refait pas l'enquête."""
    # Message de réparation : l'erreur de validation + une consigne explicite.
    # Sans la consigne, le modèle (outils bloqués par tool_choice none) s'arrête parfois
    # après son raisonnement, sans écrire de texte (observé : 1 essai sur 2).
    contenu_erreur = (
        f"Ta réponse est invalide : {erreur}. Renvoie le JSON corrigé. "
        "Réponds uniquement par le JSON, sans appeler d'outil."
    )
    messages = (
        messages
        + [  # `+` crée une NOUVELLE liste : l'historique de l'appelant reste intact
            {"role": "assistant", "content": texte_invalide},
            {
                "role": "user",
                "content": contenu_erreur,
            },  # la variable définie juste au-dessus
        ]
    )

    reponse = client.messages.create(
        model=MODELE,
        max_tokens=MAX_TOKENS_REPONSE,
        system=SYSTEM_PROMPT,
        tools=TOOLS,
        tool_choice={"type": "none"},
        messages=messages,
        output_config={"effort": EFFORT},
    )
    texte = "".join(b.text for b in reponse.content if b.type == "text")
    return texte, reponse.usage


def lancer_agent(snapshot_id):

    if os.environ.get("VARIANTE") in ("plan", "fixe"):
        from agent_plan import lancer_plan  # import tardif : agent_plan importe agent

        return lancer_plan(snapshot_id)

    messages = [{"role": "user", "content": f"Classe le snapshot {snapshot_id}."}]
    trace = []  # une entrée par itération : c'est l'audit (A6)
    texte_final = None  # À initialiser AVANT la boucle, sinon NameError si on n'arrive jamais à "final"
    tokens_cumules = 0
    appels_vus = set()  # couples (outil, arguments) déjà demandés
    nb_erreurs_outils = 0
    arret = None  # raison d'arrêt : final, repetition, erreurs_outils, plafond_tokens, plafond_iterations
    ids_vus = (
        set()
    )  # id des passages renvoyés par search_issuer_terms : seuls ceux-là peuvent être cités

    for iteration in range(1, MAX_ITERATIONS + 1):
        reponse = client.messages.create(
            model=MODELE,
            max_tokens=MAX_TOKENS_REPONSE,
            system=SYSTEM_PROMPT,
            tools=TOOLS,
            messages=messages,
            output_config={"effort": EFFORT},
        )
        u = reponse.usage
        tokens_cumules += u.input_tokens + u.output_tokens

        entree = {
            "iteration": iteration,
            "stop_reason": reponse.stop_reason,
            "blocs": [b.type for b in reponse.content],
            "entree": u.input_tokens,
            "sortie": u.output_tokens,
            "outils": [],
        }

        # Réponse coupée par max_tokens : on le NOMME, on n'attend pas que le JSON échoue plus loin
        if reponse.stop_reason == "max_tokens":
            texte_final = "".join(b.text for b in reponse.content if b.type == "text")
            trace.append(entree)
            arret = "sortie_tronquee"
            break

        # Fin normale : plus d'outil demandé. (stop_reason "max_tokens" donnerait un JSON tronqué : B2.5 le détecte)
        if reponse.stop_reason != "tool_use":
            texte_final = "".join(b.text for b in reponse.content if b.type == "text")
            trace.append(entree)
            arret = "final"
            break

        # On garde SA réponse dans l'historique, puis on répond à CHAQUE tool_use
        messages.append({"role": "assistant", "content": reponse.content})
        resultats = []
        for bloc in reponse.content:
            if bloc.type != "tool_use":
                continue
            cle = (bloc.name, json.dumps(bloc.input, sort_keys=True))
            if cle in appels_vus:
                # On trace l'appel répété AVANT de sortir : sinon l'audit ne montre pas la cause
                entree["outils"].append(
                    {"nom": bloc.name, "arguments": bloc.input, "repetition": True}
                )
                arret = "repetition"
                break
            appels_vus.add(
                cle
            )  # sans cette ligne, le test ci-dessus ne se déclenche jamais

            texte, est_erreur = executer_outil(bloc.name, bloc.input)
            if est_erreur:
                nb_erreurs_outils += 1  # compteur créé AVANT la boucle
                if nb_erreurs_outils >= 2:
                    arret = "erreurs_outils"
                    break

            if bloc.name == "search_issuer_terms" and not est_erreur:
                ids_vus.update(p["id"] for p in json.loads(texte)["passages"])

            # On garde ce que le modèle a VU : B4 vérifiera que chaque chiffre cité s'y trouve
            entree["outils"].append(
                {
                    "nom": bloc.name,
                    "arguments": bloc.input,
                    "resultat": texte,
                    "erreur": est_erreur,
                }
            )
            resultats.append(
                {
                    "type": "tool_result",
                    "tool_use_id": bloc.id,
                    "content": texte,
                    "is_error": est_erreur,
                }
            )

        trace.append(entree)
        if arret:  # sort de la boucle EXTERNE
            break
        messages.append({"role": "user", "content": resultats})
        if tokens_cumules > MAX_TOKENS_RUN:
            arret = "plafond_tokens"
            break
    else:
        arret = "plafond_iterations"  # `else` d'un for : exécuté si la boucle n'a JAMAIS fait `break`

    objet = None  # la réponse validée (dict), ou None
    erreur_validation = None  # dernier message d'erreur de validation, ou None
    valide_du_premier_coup = None  # None = pas de réponse finale à valider
    reponse_initiale = None  # la réponse AVANT réparation, gardée pour l'audit

    if arret == "final":
        obj, erreur_validation = valider(
            texte_final, snapshot_id, ids_vus
        )  # valider renvoie un COUPLE
        valide_du_premier_coup = erreur_validation is None

        if erreur_validation is not None:
            reponse_initiale = texte_final
            # Le 3e argument est le message de VALIDATION (pas `est_erreur`, qui vient des outils)
            texte_repare, usage_rep = reparer(messages, texte_final, erreur_validation)
            trace.append(
                {
                    "iteration": "reparation",
                    "entree": usage_rep.input_tokens,  # lues par le calcul du coût plus bas
                    "sortie": usage_rep.output_tokens,
                    "outils": [],
                    "erreur_corrigee": erreur_validation,  # ce qu'on a montré au modèle
                }
            )
            tokens_cumules += usage_rep.input_tokens + usage_rep.output_tokens
            texte_final = texte_repare
            obj, erreur_validation = valider(
                texte_final, snapshot_id, ids_vus
            )  # on REVALIDE : une seule réparation

        if erreur_validation is None:
            objet = obj.model_dump()
        else:
            arret = "json_invalide"

    # Coût réel : on additionne ce que la trace a enregistré, puis on convertit
    tokens_entree = sum(e["entree"] for e in trace)
    tokens_sortie = sum(e["sortie"] for e in trace)
    cout_usd = (tokens_entree * PRIX_ENTREE + tokens_sortie * PRIX_SORTIE) / 1_000_000

    resultat = {
        "snapshot_id": snapshot_id,
        "arret": arret,
        "reponse": texte_final,
        "reponse_initiale": reponse_initiale,  # None si pas de réparation
        "valide": objet is not None,
        "valide_du_premier_coup": valide_du_premier_coup,
        "erreur_validation": erreur_validation,
        "objet": objet,
        "tokens": tokens_cumules,
        "cout_usd": round(cout_usd, 6),
        "trace": trace,
    }

    with open("data/traces.jsonl", "a", encoding="utf-8") as f:
        f.write(
            json.dumps(resultat, ensure_ascii=False) + "\n"
        )  # une ligne = une exécution
    return resultat
