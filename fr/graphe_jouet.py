# graphe_jouet.py : un mini-graphe qui reproduit la FORME de BasisWatch, sans appel API (coût 0 $).
from typing import TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt


# 1) L'ÉTAT : le dictionnaire partagé que tous les nœuds lisent et complètent.
class Etat(
    TypedDict, total=False
):  # total=False : toutes les clés sont facultatives au départ
    snapshot_id: str  # entrée
    etiquette: str  # rempli par le nœud "classer"
    escalade: bool  # rempli par le nœud "classer"
    decision_humaine: str  # rempli par le nœud "validation_humaine"
    statut: str  # rempli par le nœud "rapport"


# 2) LES NŒUDS : des fonctions qui reçoivent l'état et renvoient seulement ce qu'elles CHANGENT.
def classer(etat: Etat) -> dict:
    # Dans BasisWatch, ce nœud appellera lancer_agent(snapshot_id). Ici : une fausse décision.
    candidat = etat["snapshot_id"].endswith("CANDIDAT")
    return {
        "etiquette": "CANDIDAT" if candidat else "PAS_D_ECART",
        "escalade": candidat,
    }


def validation_humaine(etat: Etat) -> dict:
    # interrupt() ARRÊTE le graphe ici et sort la charge utile vers l'appelant.
    # Quand on reprend avec Command(resume=X), interrupt() RETOURNE X, et le nœud continue.
    reponse = interrupt(
        {"question": "Valider cette alerte ?", "etiquette": etat["etiquette"]}
    )
    return {"decision_humaine": reponse}


def rapport(etat: Etat) -> dict:
    return {
        "statut": f"{etat['etiquette']} | humain : {etat.get('decision_humaine', 'non requis')}"
    }


# 3) L'ARÊTE CONDITIONNELLE : une fonction du CODE qui lit l'état et renvoie le nom du prochain nœud.
def apres_classer(etat: Etat) -> str:
    return "validation_humaine" if etat["escalade"] else "rapport"


# 4) LE CÂBLAGE
g = StateGraph(Etat)  # on déclare la forme de l'état
g.add_node("classer", classer)  # nom du nœud, fonction
g.add_node("validation_humaine", validation_humaine)
g.add_node("rapport", rapport)
g.add_edge(START, "classer")  # arête fixe : on commence par "classer"
g.add_conditional_edges("classer", apres_classer, ["validation_humaine", "rapport"])
g.add_edge("validation_humaine", "rapport")
g.add_edge("rapport", END)

# 5) LE CHECKPOINTER : sauvegarde l'état après chaque nœud, sous un thread_id.
#    Sans lui, interrupt() ne peut pas reprendre : il n'y aurait nulle part où retrouver l'état.
app = g.compile(checkpointer=InMemorySaver())

if __name__ == "__main__":
    # Cas 1 : pas d'escalade, le graphe va jusqu'au bout.
    cfg1 = {"configurable": {"thread_id": "run-1"}}  # un thread_id = un run
    print("cas 1 :", app.invoke({"snapshot_id": "S1_PAS_D_ECART"}, cfg1))

    # Cas 2 : escalade, le graphe s'arrête dans validation_humaine.
    cfg2 = {"configurable": {"thread_id": "run-2"}}
    sortie = app.invoke({"snapshot_id": "S2_CANDIDAT"}, cfg2)
    print("cas 2, pause :", sortie)  # contient la clé "__interrupt__"
    print("prochain nœud :", app.get_state(cfg2).next)  # ('validation_humaine',)

    # Reprise : même thread_id, et Command(resume=...) fournit la réponse de l'humain.
    print("cas 2, reprise :", app.invoke(Command(resume="valide"), cfg2))
