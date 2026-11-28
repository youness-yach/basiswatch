# test_graphe.py : teste le ROUTAGE du graphe avec un faux agent (aucun appel API, coût 0 $).
import uuid

from langgraph.types import Command

import graphe

graphe.FICHIER_DECISIONS = (
    "data/decisions_test.jsonl"  # les tests n'écrivent pas dans les vraies décisions
)


def faux_agent(etiquette, escalade=False, objet_vide=False):
    # Renvoie une fonction qui imite lancer_agent avec une réponse choisie
    def f(sid):
        if objet_vide:
            return {"objet": None, "arret": "repetition", "cout_usd": 0.001}
        return {
            "objet": {
                "etiquette": etiquette,
                "escalade": escalade,
                "justification": "j",
                "chiffres_cites": [],
            },
            "arret": "final",
            "cout_usd": 0.001,
        }

    return f


def lancer(agent_fn, regles_etiquette):
    graphe.lancer_agent = agent_fn  # on remplace l'agent réel par le faux
    graphe.regles_seules = lambda sid: {
        "etiquette": regles_etiquette
    }  # et les règles par une réponse fixe
    cfg = {"configurable": {"thread_id": uuid.uuid4().hex}}  # un thread neuf par cas
    return cfg, graphe.app.invoke({"snapshot_id": "X"}, cfg)


# cas 1 : accord, pas d'escalade -> aucun humain
cfg, s = lancer(faux_agent("PAS_D_ECART"), "PAS_D_ECART")
assert "__interrupt__" not in s and s["origine"] == "auto"

# cas 2 : désaccord -> pause, puis reprise
cfg, s = lancer(faux_agent("PAS_D_ECART"), "FRAIS")
assert "__interrupt__" in s
s = graphe.app.invoke(Command(resume="rejeter"), cfg)
assert s["origine"] == "humain" and s["decision_humaine"] == "rejeter"

# cas 3 : accord mais CANDIDAT (escalade) -> pause
cfg, s = lancer(faux_agent("CANDIDAT", escalade=True), "CANDIDAT")
assert "__interrupt__" in s

# cas 4 : l'agent a échoué (objet None) -> pause
cfg, s = lancer(faux_agent(None, objet_vide=True), "PAS_D_ECART")
assert "__interrupt__" in s

print("graphe : 4 cas OK")
