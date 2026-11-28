# executer.py : exécute l'outil demandé par le modèle. C'est TON code qui l'exécute, pas le modèle (A3).
import json
from config import Q_REF_USD
from outils import (
    get_market_status,
    get_underlying_quote,
    get_token_book,
    get_corporate_actions,
    compute_basis,
    search_issuer_terms,
)

# Nom vu par le modèle -> fonction Python
FONCTIONS = {
    "get_market_status": get_market_status,
    "get_underlying_quote": get_underlying_quote,
    "get_token_book": get_token_book,
    "get_corporate_actions": get_corporate_actions,
    "compute_basis": compute_basis,
    "search_issuer_terms": search_issuer_terms,
}
# Ces deux outils reçoivent Q depuis la config, JAMAIS depuis le modèle
AVEC_Q = {"get_token_book", "compute_basis"}


def executer_outil(nom, arguments):
    """Retourne (texte_json, est_erreur). Ne lève jamais d'exception : une erreur est une donnée."""
    # 1. Outil inconnu : on le dit au modèle, rien ne plante (règle d'arrêt A6 : 2 erreurs -> escalade)
    if nom not in FONCTIONS:
        return (
            json.dumps({"erreur": f"outil inconnu : {nom}"}, ensure_ascii=False),
            True,
        )

    # search_issuer_terms prend une requête texte (pas de snapshot_id) : traitée avant le test du snapshot_id
    if nom == "search_issuer_terms":
        try:
            resultat = search_issuer_terms(arguments.get("query"))
        except Exception as e:
            resultat = {"erreur": f"exception dans {nom} : {e}"}
        texte = json.dumps(resultat, ensure_ascii=False, separators=(",", ":"))
        return texte, ("erreur" in resultat)

    # 2. snapshot_id : .get() renvoie None s'il manque (arguments["..."] lèverait KeyError)
    snapshot_id = arguments.get("snapshot_id")
    if not isinstance(snapshot_id, str) or snapshot_id == "":
        return (
            json.dumps(
                {"erreur": "snapshot_id manquant ou invalide"}, ensure_ascii=False
            ),
            True,
        )

    # 3-4. Appel protégé : une exception dans un outil devient une donnée, pas un plantage
    try:
        fonction = FONCTIONS[
            nom
        ]  # `nom` est un TEXTE ; la FONCTION est dans le dictionnaire
        if nom in AVEC_Q:
            resultat = fonction(
                snapshot_id, Q_REF_USD
            )  # Q vient de la config, jamais du modèle
        else:
            resultat = fonction(snapshot_id)
    except Exception as e:
        resultat = {
            "erreur": f"exception dans {nom} : {e}"
        }  # un texte, donc compatible JSON

    # 5. Un seul `return` pour tous les cas : (texte JSON compact, est_erreur)
    texte = json.dumps(resultat, ensure_ascii=False, separators=(",", ":"))
    return texte, ("erreur" in resultat)
