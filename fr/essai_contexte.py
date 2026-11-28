# essai_contexte.py : agent (boucle inchangée) + étape contexte
from agent import lancer_agent
from contexte import ajouter_contexte

CAS = [
    "SYNTH-03_SPY",
    "SYNTH-04_AAPL",
    "SYNTH-05_AAPL",
    "SYNTH-06_SPY",
    "SYNTH-07_MSFT",
    "SYNTH-08_TSLA",
    "SYNTH-09_SPY",
    "SYNTH-10_NVDA",
    "20261124T193020Z_AAPL",
    "20261122T172135Z_SPY",
]  # les deux derniers : témoins, aucun contexte attendu
for sid in CAS:
    r = lancer_agent(sid)
    c = ajouter_contexte(r["objet"])
    et = (r["objet"] or {}).get("etiquette")
    print(
        sid,
        "|",
        r["arret"],
        "|",
        et,
        "| agent",
        r["cout_usd"],
        "$ | contexte",
        round(c["cout_usd"], 6),
        "$",
    )
    print("   requête  :", c["requete"])
    print("   contexte :", c["contexte_emetteur"])
    print("   sources  :", c["sources_docs"])
