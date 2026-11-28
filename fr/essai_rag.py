# essai_rag.py : lance l'agent sur quelques snapshots et affiche le contexte émetteur et les outils appelés
import sys
from agent import lancer_agent

for sid in sys.argv[1:]:
    r = lancer_agent(sid)
    o = r["objet"] or {}
    print(sid, "|", r["arret"], "|", o.get("etiquette"), "|", r["cout_usd"], "$")
    print("   contexte :", o.get("contexte_emetteur"))
    print("   sources  :", o.get("sources_docs"))
    print("   outils   :", [t["nom"] for e in r["trace"] for t in e["outils"]])
