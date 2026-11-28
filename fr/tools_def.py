# tools_def.py : les cinq outils tels que l'API les reçoit.
# Le nom, la description et le schéma sont ENVOYÉS ET PAYÉS à chaque itération de la boucle (A3) :
# une ou deux phrases par outil, pas plus.

# Un seul argument visible du modèle. Q n'y figure pas : il vient de config.py (Q_REF_USD).
ARG_SNAPSHOT = {
    "type": "object",
    "properties": {"snapshot_id": {"type": "string"}},
    "required": ["snapshot_id"],
}

TOOLS = [
    {
        "name": "get_market_status",
        "description": (
            "Session américaine au moment du snapshot (nuit, pre_marche, reguliere, apres_bourse, "
            "weekend, ferie), marché ouvert ou non, âge du dernier prix de l'action en heures, "
            "statut de la paire du token. Âge None si aucune barre n'existe."
        ),
        "input_schema": ARG_SNAPSHOT,
    },
    {
        "name": "get_underlying_quote",
        "description": (
            "Dernier prix de l'action sous-jacente au moment du snapshot : dernier_close, "
            "heure_derniere_barre_utc, age_barre_min (minutes). "
            "Si aucune barre n'existe, renvoie statut 'absent' (donnée manquante, pas un prix nul)."
        ),
        "input_schema": ARG_SNAPSHOT,
    },
    {
        "name": "get_token_book",
        "description": (
            "Carnet du token pour la taille de référence fixée par la configuration (non modifiable) : "
            "prix_moyen_ask, prix_moyen_bid, spread_bp (aller-retour, en bp), "
            "age_maj_max_s (secondes depuis la mise à jour la plus récente du carnet), "
            "absorbe (false si la taille dépasse la profondeur stockée ; les prix valent alors None)."
        ),
        "input_schema": ARG_SNAPSHOT,
    },
    {
        "name": "get_corporate_actions",
        "description": (
            "Événements sur titre (dividende, split...) du sous-jacent. Renvoie statut et evenements. "
            "Le statut 'non_collecte' signifie que l'information n'a PAS été collectée : "
            "ce n'est pas la preuve qu'il n'y a aucun événement ; EVENEMENT_TITRE est alors non évaluable."
        ),
        "input_schema": ARG_SNAPSHOT,
    },
    {
        "name": "compute_basis",
        "description": (
            "Écarts entre le token et l'action, en bp, pour la taille de référence. "
            "token_cher : on vend le token au bid moyen et on achète l'action. "
            "token_bon_marche : on achète le token à l'ask moyen et on vend l'action. "
            "Champs : prix_ref, ecart_brut_token_cher_bp, ecart_brut_token_bon_marche_bp, "
            "net_*_10 et net_*_80 (même écart après 10 bp ou 80 bp de frais). "
            "Positif = profit. Valeurs None si le carnet n'absorbe pas la taille."
        ),
        "input_schema": ARG_SNAPSHOT,
    },
]
