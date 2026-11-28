# essai_lot.py : lance l'agent sur plusieurs snapshots et résume. Coût total attendu : < 0,01 $
import json
from agent import lancer_agent

IDS = ["20261123T193513Z_TSLA"] * 5  # même snapshot, 5 fois : hasard ou propre à TSLA ?

for sid in IDS:
    r = lancer_agent(sid)
    etiquette = r["objet"]["etiquette"] if r["objet"] else None
    print(etiquette, r["valide_du_premier_coup"], r["arret"])  # compté, pas fatal
    print(
        sid,
        r["arret"],
        "iterations:",
        len(r["trace"]),
        "tokens:",
        r["tokens"],
        "cout:",
        r["cout_usd"],
    )
