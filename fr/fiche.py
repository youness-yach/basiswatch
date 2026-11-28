# fiche.py : fiche brute par snapshot, SANS l'étiquette de l'agent ni des règles (étiquetage à l'aveugle).
# Usage : python fiche.py                       (tous les snapshots de data/snapshots.jsonl)
#         python fiche.py 20261123T193513Z_TSLA (un seul)
import json
import sys

from executer import executer_outil


def appel(nom, sid):
    texte, _ = executer_outil(nom, {"snapshot_id": sid})
    return json.loads(texte)


def fiche(sid):
    st = appel("get_market_status", sid)
    q = appel("get_underlying_quote", sid)
    lv = appel("get_token_book", sid)
    b = appel("compute_basis", sid)
    print(sid)
    print(
        "  session :",
        st.get("session"),
        "| marché ouvert :",
        st.get("marche_us_ouvert"),
        "| cote :",
        q.get("statut", "présente"),
    )
    print(
        "  âge barre (min) :",
        q.get("age_barre_min"),
        "| âge carnet (s) :",
        lv.get("age_maj_max_s"),
        "| absorbe :",
        lv.get("absorbe"),
    )
    print(
        "  spread (bp) :",
        lv.get("spread_bp"),
        "| brut cher :",
        b.get("ecart_brut_token_cher_bp"),
        "| brut bon marché :",
        b.get("ecart_brut_token_bon_marche_bp"),
    )
    print(
        "  net 10 bp cher :",
        b.get("net_token_cher_10"),
        "| net 10 bp bon marché :",
        b.get("net_token_bon_marche_10"),
    )


if __name__ == "__main__":
    if len(sys.argv) > 1:
        ids = sys.argv[1:]
    else:
        ids = [
            json.loads(l)["snapshot_id"]
            for l in open("data/snapshots.jsonl", encoding="utf-8")
            if l.strip()
        ]
    for sid in ids:
        fiche(sid)
