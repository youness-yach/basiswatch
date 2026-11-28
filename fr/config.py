import os

# config.py : paramètres de l'agent. Fixés AVANT de regarder les résultats de B4 (A4, A6).
Q_REF_USD = (
    1000  # taille de référence, décidée en B1 (règle : 80 % des livres <= 10 bp)
)
FRAIS_SCENARIOS_BP = (10, 80)  # scénarios de frais en bp : à sourcer et dater
SEUIL_BARRE_MIN = 5  # marché ouvert : barre sous-jacent plus vieille -> DONNEE_PERIMEE
# (≈ 4x le max observé en séance ouverte : 1,3 min)
SEUIL_CARNET_S = (
    120  # marché ouvert : dernière maj du carnet plus vieille -> DONNEE_PERIMEE
)
# (≈ 3,4x le max observé : 35 s, un week-end calme)
MARGE_CANDIDAT_BP = 25  # net minimum après frais pour CANDIDAT
# (bruit sur 1 min : 8 à 22,5 bp en séance régulière ; provisoire)

MODELE = os.environ.get(
    "MODELE", "claude-haiku-5-5"
)  # se change depuis le terminal, sans toucher au code
PRIX = {  # $ par million de tokens : (entrée, sortie)
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
}
PRIX_ENTREE, PRIX_SORTIE = PRIX[
    MODELE
]  # le prix suit le modèle : sans cela, Sonnet serait facturé 20 fois trop bas dans les rapports
MAX_ITERATIONS = 6
MAX_TOKENS_RUN = 20_000  # provisoire : à remplacer par 2x le maximum observé après B2.6
MAX_TOKENS_REPONSE = 1500

EFFORT = os.environ.get(
    "EFFORT", "low"
)  # défaut retenu après évaluation (section 6) ; "medium" ou "high" via la variable d'environnement
