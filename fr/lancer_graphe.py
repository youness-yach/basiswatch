# lancer_graphe.py : lance le graphe sur UN snapshot ; si un humain doit trancher, pose la question dans le terminal.
# Usage : python lancer_graphe.py 20261123T193513Z_TSLA
import json
import sys
import uuid

from langgraph.types import Command

from graphe import app


def lancer(snapshot_id):
    # thread_id unique par run : sinon deux runs du même snapshot partageraient le même état sauvegardé
    cfg = {"configurable": {"thread_id": f"{snapshot_id}-{uuid.uuid4().hex[:6]}"}}
    sortie = app.invoke({"snapshot_id": snapshot_id}, cfg)
    while "__interrupt__" in sortie:  # tant que le graphe attend un humain
        question = sortie["__interrupt__"][
            0
        ].value  # ce que validation_humaine a passé à interrupt()
        print(json.dumps(question, ensure_ascii=False, indent=2))
        reponse = input("valider ou rejeter ? ").strip()
        sortie = app.invoke(
            Command(resume=reponse), cfg
        )  # même cfg = même thread_id : on reprend CE run
    return sortie


if __name__ == "__main__":
    final = lancer(sys.argv[1])
    print(
        "origine :",
        final["origine"],
        "| accord :",
        final["accord"],
        "| coût :",
        final["cout_usd"],
    )
