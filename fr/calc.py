# calc.py · B1.4 : calculs purs. Aucun réseau, aucun fichier, aucun LLM (A4).
from datetime import datetime
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")  # gère seul l'heure d'hiver / d'été
JOURS_FERIES = {"2026-11-26"}  # Thanksgiving ; à vérifier sur le calendrier NYSE

# Frontières des séances, en minutes depuis minuit (heure de New York)
OUVERTURE_PRE = 4 * 60  # 240  -> 04:00
OUVERTURE_REG = 9 * 60 + 30  # 570  -> 09:30
FERMETURE_REG = 16 * 60  # 960  -> 16:00
FERMETURE_APRES = 20 * 60  # 1200 -> 20:00


def prix_moyen_pour_taille(niveaux, q_usd):
    """Prix moyen pour exécuter q_usd dollars en parcourant le carnet du meilleur niveau au pire.
    niveaux : liste de [prix, volume, timestamp]; prix et volume sont des chaînes, comme reçus de Kraken.
    Retourne None si le carnet est trop mince pour absorber q_usd."""
    reste = q_usd  # dollars qu'il reste à exécuter
    unites = 0.0  # unités de token obtenues
    for prix_txt, volume_txt, _ts in niveaux:
        prix = float(
            prix_txt
        )  # conversion en nombre ICI seulement, au moment du calcul
        valeur_niveau = prix * float(volume_txt)  # dollars disponibles à ce niveau
        pris = min(
            reste, valeur_niveau
        )  # le moins entre ce qu'il reste et ce que le niveau offre
        unites += pris / prix
        reste -= pris
        if (
            reste <= 1e-9
        ):  # jamais « == 0 » avec des flottants : il reste des miettes d'arrondi
            break
    if reste > 1e-9:
        return None  # carnet épuisé avant d'atteindre q_usd
    return q_usd / unites  # dollars dépensés ÷ unités obtenues = prix moyen


def ecart_brut_bp(prix_token, prix_sj):
    """Écart en points de base (bp) : 1 bp = 0,01 %. Positif = le token est plus cher que le sous-jacent."""
    ecart = prix_token - prix_sj
    ecart_brut = ecart / prix_sj * 10000
    return ecart_brut


def ecart_net_bp(sens, prix_moyen_token, prix_sj, frais_bp, demi_spread_ref_bp=0.0):
    """sens : "token_bon_marche" ou "token_cher". Écart NET en bp, après frais et demi-spread du sous-jacent."""
    if sens == "token_bon_marche":
        brut = (
            prix_sj / prix_moyen_token - 1
        ) * 10000  # à toi : voir l'exemple ci-dessus
    elif sens == "token_cher":
        brut = (prix_moyen_token / prix_sj - 1) * 10000  # à toi : le sens inverse
    else:
        raise ValueError(
            f"sens inconnu : {sens}"
        )  # un mot inconnu doit faire échouer bruyamment
    return brut - frais_bp - demi_spread_ref_bp


def spread_bp(prix_ask, prix_bid):
    """Écart ask − bid en bp, rapporté au milieu. C'est le coût d'un aller-retour à cette taille."""
    milieu = (prix_ask + prix_bid) / 2
    return (prix_ask - prix_bid) / milieu * 10000


def session_us(dt_utc):
    # 1. Même instant, exprimé à New York (on garde le résultat !)
    dt_ny = dt_utc.astimezone(NY)

    # 2. Trois nombres à comparer
    minutes = dt_ny.hour * 60 + dt_ny.minute
    jour = dt_ny.weekday()
    date_txt = dt_ny.date().isoformat()

    # 3. Les cas qui écrasent tout : week-end (ven. 20:00 -> dim. 20:00), puis férié
    if (
        (jour == 4 and minutes >= FERMETURE_APRES)
        or jour == 5
        or (jour == 6 and minutes < FERMETURE_APRES)
    ):
        return "weekend"
    if date_txt in JOURS_FERIES:
        return "ferie"
    if minutes >= OUVERTURE_PRE and minutes < OUVERTURE_REG:
        return "pre_marche"
    if minutes >= OUVERTURE_REG and minutes < FERMETURE_REG:
        return "reguliere"
    if minutes >= FERMETURE_REG and minutes < FERMETURE_APRES:
        return "apres_bourse"
    if minutes >= FERMETURE_APRES or minutes < OUVERTURE_PRE:
        return "nuit"
