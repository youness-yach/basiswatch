# rapport_txt.py : écrit un rapport lisible (un fichier .txt par exécution) dans le dossier rapports/.
# Différence avec data/decisions.jsonl : ce journal-là est pour la machine (une ligne par cas, ajout seulement) ;
# le rapport est le document qu'un humain lit.
import json
import os
from datetime import datetime

DOSSIER_RAPPORTS = "rapports"


def virgule(x, nb=4):
    return f"{x:.{nb}f}".replace(".", ",")  # 0.0031 -> 0,0031


def description_auto(resultats, mode):
    n = len(resultats)
    escalades = sum(1 for s in resultats if (s.get("objet") or {}).get("escalade"))
    humains = sum(1 for s in resultats if s.get("origine") == "humain")
    desaccords = sum(1 for s in resultats if s.get("accord") is False)
    cout = sum(
        (s.get("cout_usd") or 0.0) + (s.get("cout_contexte_usd") or 0.0)
        for s in resultats
    )
    return (
        f"{n} snapshot{'s' if n > 1 else ''}, mode {mode}, {escalades} escalade(s), {humains} décision(s) humaine(s), "
        f"{desaccords} désaccord(s) agent/règles, coût {virgule(cout)} $."
    )


def ecrire_rapport(resultats, mode, note=None):
    """resultats = liste des états finaux du graphe (un par snapshot). Renvoie le chemin du fichier."""
    os.makedirs(DOSSIER_RAPPORTS, exist_ok=True)
    maintenant = datetime.now()
    titre = "BasisWatch · rapport du " + maintenant.strftime("%Y-%m-%d %H:%M:%S")
    chemin = os.path.join(
        DOSSIER_RAPPORTS, maintenant.strftime("%Y-%m-%d_%H%M%S") + ".txt"
    )
    lignes = [
        titre,
        "Description : " + (note or description_auto(resultats, mode)),
        "=" * 70,
    ]
    for s in resultats:
        o = s.get("objet") or {}
        lignes.append("")
        lignes.append(f"[{o.get('ticker', '?')}] {s['snapshot_id']}")
        if not o:
            lignes.append(
                f"  Aucune étiquette valide de l'agent (arrêt : {s.get('arret')}) ; règles : {s.get('etiquette_regles')}"
            )
        else:
            lignes.append(
                f"  Étiquette agent : {o.get('etiquette')} | règles : {s.get('etiquette_regles')} | accord : {'oui' if s.get('accord') else 'non'}"
            )
            lignes.append(
                f"  Escalade : {'oui' if o.get('escalade') else 'non'} | origine : {s.get('origine')} | arrêt : {s.get('arret')}"
            )
            lignes.append(f"  Justification : {o.get('justification')}")
            lignes.append(
                f"  Chiffres cités : {json.dumps(o.get('chiffres_cites'), ensure_ascii=False)}"
            )
        if s.get("contexte_emetteur"):
            lignes.append(
                f"  Contexte émetteur : {s['contexte_emetteur']} (sources : {', '.join(s.get('sources_docs', []))})"
            )
        if s.get("decision_humaine"):
            lignes.append(f"  Décision humaine : {s['decision_humaine']}")
        lignes.append(
            f"  Coût : {virgule(s.get('cout_usd') or 0.0, 5)} $ + contexte {virgule(s.get('cout_contexte_usd') or 0.0, 5)} $ | durée {s.get('duree_s')} s"
        )
    with open(chemin, "w", encoding="utf-8") as f:
        f.write("\n".join(lignes) + "\n")
    return chemin
