# graphe.py : le graphe LangGraph de BasisWatch (B3).
# classer (LLM) -> critique (code) -> [validation_humaine] -> rapport
import json
from typing import TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from contexte import ajouter_contexte, REQUETE_PAR_ETIQUETTE

from agent import lancer_agent  # la boucle de B2, utilisée telle quelle comme un nœud
from regles import regles_seules  # la cascade en code, sans LLM

FICHIER_DECISIONS = (
    "data/decisions.jsonl"  # une ligne par run ; les tests le redirigent ailleurs
)


# 1) L'ÉTAT : tout ce que les nœuds échangent. Valeurs simples (str, bool, dict) : le checkpointer doit pouvoir les sauvegarder.
class Etat(TypedDict, total=False):
    snapshot_id: str  # entrée
    objet: dict | None  # réponse validée de l'agent (None si l'agent a échoué)
    arret: str  # motif d'arrêt de la boucle ("final", "repetition", ...)
    cout_usd: float  # coût de l'appel de l'agent
    etiquette_regles: str | None  # étiquette recalculée en code par la critique
    accord: bool  # agent et règles donnent-ils la même étiquette ?
    motif_critique: str  # explication lisible de la critique
    decision_humaine: str  # "valider" ou "rejeter", rempli à la reprise
    origine: str  # "auto" (aucun humain) ou "humain"
    contexte_emetteur: (
        str | None
    )  # phrase de contexte tirée des documents de l'émetteur (ou None)
    sources_docs: list  # id des passages cités
    cout_contexte_usd: float  # coût de l'étape contexte


# 2) NŒUD classer : l'agent LLM. On ne garde dans l'état que ce dont la suite a besoin (la trace complète est déjà dans traces.jsonl).
def classer(etat: Etat) -> dict:
    r = lancer_agent(etat["snapshot_id"])
    return {"objet": r["objet"], "arret": r["arret"], "cout_usd": r["cout_usd"]}


# 3) NŒUD critique : recalcule l'étiquette EN CODE et la compare à celle du modèle.
def critique(etat: Etat) -> dict:
    objet = etat["objet"]
    try:
        regles = regles_seules(etat["snapshot_id"])["etiquette"]
    except Exception as e:  # un outil en erreur ne doit pas faire planter le graphe
        regles = None
        erreur = f"règles en erreur : {type(e).__name__}"
    if objet is None:
        return {
            "etiquette_regles": regles,
            "accord": False,
            "motif_critique": f"agent sans réponse valide (arrêt : {etat['arret']})",
        }
    if regles is None:
        return {"etiquette_regles": None, "accord": False, "motif_critique": erreur}
    accord = objet["etiquette"] == regles
    motif = (
        "accord"
        if accord
        else f"désaccord : agent {objet['etiquette']}, règles {regles}"
    )
    return {"etiquette_regles": regles, "accord": accord, "motif_critique": motif}


# 4) ARÊTE CONDITIONNELLE : le CODE décide si un humain intervient.
def apres_critique(etat: Etat) -> str:
    if etat["objet"] is None or not etat["accord"] or etat["objet"]["escalade"]:
        return "validation_humaine"
    return "rapport"


# NŒUD contexte : le CODE le déclenche seulement pour FRAIS, LIQUIDITE, CANDIDAT (B5)
def contexte(etat: Etat) -> dict:
    c = ajouter_contexte(etat["objet"])
    return {
        "contexte_emetteur": c["contexte_emetteur"],
        "sources_docs": c["sources_docs"],
        "cout_contexte_usd": c["cout_usd"],
    }


def apres_critique_ou_contexte(etat: Etat) -> str:
    objet = etat["objet"]
    if objet is not None and objet["etiquette"] in REQUETE_PAR_ETIQUETTE:
        return "contexte"
    return apres_critique(etat)  # sinon, même décision qu'avant


# 5) NŒUD validation_humaine : pause. interrupt() est volontairement la PREMIÈRE instruction :
#    à la reprise, le nœud repart de son début (tout ce qui précède s'exécuterait deux fois).
def validation_humaine(etat: Etat) -> dict:
    objet = etat["objet"] or {}
    reponse = interrupt(
        {
            "snapshot_id": etat["snapshot_id"],
            "etiquette_agent": objet.get("etiquette"),
            "etiquette_regles": etat["etiquette_regles"],
            "critique": etat["motif_critique"],
            "justification": objet.get("justification"),
            "chiffres_cites": objet.get("chiffres_cites"),
            "contexte_emetteur": etat.get("contexte_emetteur"),
        }
    )
    return {"decision_humaine": reponse}


# 6) NŒUD rapport : écrit la décision finale (une ligne par run) dans FICHIER_DECISIONS.
def rapport(etat: Etat) -> dict:
    objet = etat["objet"] or {}
    origine = "humain" if "decision_humaine" in etat else "auto"
    ligne = {
        "snapshot_id": etat["snapshot_id"],
        "etiquette_agent": objet.get("etiquette"),
        "etiquette_regles": etat["etiquette_regles"],
        "accord": etat["accord"],
        "origine": origine,
        "decision_humaine": etat.get("decision_humaine"),
        "arret": etat["arret"],
        "cout_usd": etat["cout_usd"],
        "cout_contexte_usd": etat.get("cout_contexte_usd", 0.0),
        "contexte_emetteur": etat.get("contexte_emetteur"),
        "sources_docs": etat.get("sources_docs", []),
    }
    with open(
        FICHIER_DECISIONS, "a", encoding="utf-8"
    ) as f:  # "a" = ajout, jamais d'écrasement
        f.write(json.dumps(ligne, ensure_ascii=False) + "\n")
    return {"origine": origine}


# 7) CÂBLAGE
g = StateGraph(Etat)
g.add_node("classer", classer)
g.add_node("critique", critique)
g.add_node("validation_humaine", validation_humaine)
g.add_node("rapport", rapport)
g.add_node("contexte", contexte)
g.add_edge(START, "classer")
g.add_edge("classer", "critique")
g.add_conditional_edges(
    "critique",
    apres_critique_ou_contexte,
    ["contexte", "validation_humaine", "rapport"],
)
g.add_conditional_edges("contexte", apres_critique, ["validation_humaine", "rapport"])
g.add_edge("validation_humaine", "rapport")
g.add_edge("rapport", END)

app = g.compile(checkpointer=InMemorySaver())
