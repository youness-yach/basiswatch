# regles.py : la cascade du prompt appliquée EN CODE, sans LLM (critique de B3 et base de comparaison de B4).
import json

from config import MARGE_CANDIDAT_BP, SEUIL_BARRE_MIN, SEUIL_CARNET_S
from executer import executer_outil


def regles_seules(snapshot_id):
    """Retourne {"etiquette": ..., "escalade": ...} en appliquant les règles 1 à 8 dans l'ordre."""

    def appel(nom):
        # executer_outil renvoie (texte_json, est_erreur) ; on décode le JSON en dictionnaire
        texte, _ = executer_outil(nom, {"snapshot_id": snapshot_id})
        return json.loads(texte)

    statut = appel("get_market_status")
    cote = appel("get_underlying_quote")

    # règle 1 : pas de cote pour le sous-jacent -> NON_CLASSABLE (escalade)
    if cote.get("statut") == "absent":
        return {"etiquette": "NON_CLASSABLE", "escalade": True}

    # règle 2 : marché fermé -> MARCHE_FERME
    if not statut["marche_us_ouvert"]:
        return {"etiquette": "MARCHE_FERME", "escalade": False}

    # règle 3 : marché ouvert mais données trop vieilles -> DONNEE_PERIMEE
    # On n'appelle le carnet qu'ici (après les règles 1 et 2) : c'est l'ordre du prompt, et ça économise des appels.
    # ">" comme dans le prompt (strictement plus vieux que le seuil) ; "or 0" évite un TypeError si l'âge est None.
    livre = appel("get_token_book")
    barre_perimee = cote["age_barre_min"] > SEUIL_BARRE_MIN
    carnet_perime = (livre.get("age_maj_max_s") or 0) > SEUIL_CARNET_S
    if barre_perimee or carnet_perime:
        return {"etiquette": "DONNEE_PERIMEE", "escalade": False}

    # règle 4 : EVENEMENT_TITRE. Les événements ne sont pas collectés (get_corporate_actions renvoie
    # "non_collecte"), donc la règle ne peut jamais se déclencher : volontairement absente pour l'instant.

    # règle 5 : le carnet n'absorbe pas la taille de référence -> LIQUIDITE
    if not livre["absorbe"]:
        return {"etiquette": "LIQUIDITE", "escalade": False}

    # règles 6 à 8 : on compare les écarts à la marge. Ici absorbe est vrai, donc les écarts sont des nombres.
    base = appel("compute_basis")
    bruts = [base["ecart_brut_token_cher_bp"], base["ecart_brut_token_bon_marche_bp"]]
    nets = [
        base["net_token_cher_10"],
        base["net_token_bon_marche_10"],
    ]  # nets pour 10 bp de frais

    # règle 6 : aucun écart brut n'atteint la marge -> PAS_D_ECART (un écart négatif n'est jamais un profit)
    if max(bruts) < MARGE_CANDIDAT_BP:
        return {"etiquette": "PAS_D_ECART", "escalade": False}

    # règle 7 : un brut atteint la marge mais aucun net (après frais) -> FRAIS
    if max(nets) < MARGE_CANDIDAT_BP:
        return {"etiquette": "FRAIS", "escalade": False}

    # règle 8 : un net atteint la marge -> CANDIDAT (à faire valider par un humain)
    return {"etiquette": "CANDIDAT", "escalade": True}
