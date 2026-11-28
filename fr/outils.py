# outils.py : les cinq outils de l'agent. Lecture seule : aucun réseau, aucune écriture (A5, A6).
import json
from calc import prix_moyen_pour_taille, spread_bp, ecart_net_bp, session_us
import os
from datetime import datetime

FICHIER = "data/snapshots.jsonl"
FICHIER_SYNTH = "data/snapshots_synth.jsonl"  # cas limites fabriqués (B4.2) ; ce fichier peut ne pas exister


def charger_snapshot(snapshot_id):
    """Retourne le dictionnaire du snapshot, ou None s'il n'existe pas. Ne lève jamais d'exception."""
    for chemin in (
        FICHIER,
        FICHIER_SYNTH,
    ):  # d'abord les vrais snapshots, ensuite les synthétiques
        if not os.path.exists(
            chemin
        ):  # pas de fichier synthétique : on passe au suivant
            continue
        with open(chemin, encoding="utf-8") as f:
            for ligne in f:
                if not ligne.strip():  # ignore une éventuelle ligne vide
                    continue
                snap = json.loads(ligne)
                if snap["snapshot_id"] == snapshot_id:
                    return snap
    return None


SESSIONS_FERMEES = (
    "nuit",
    "weekend",
    "ferie",
)  # tout le reste = le marché cote (pré/après compris)


def get_market_status(snapshot_id):
    """Session US au moment du carnet + âge du dernier prix du sous-jacent."""
    snap = charger_snapshot(snapshot_id)
    if snap is None:
        # une erreur est une DONNÉE : le modèle la lit, rien ne plante
        return {"erreur": f"snapshot inconnu : {snapshot_id}"}

    # 1. Instant de référence = l'appel du CARNET (pas collected_at_utc, qui est le début du passage)
    t_carnet = datetime.fromisoformat(snap["token"]["depth_call_at_utc"])

    # 2. Session
    session = session_us(t_carnet)

    # 3. Âge du dernier prix du sous-jacent, en heures
    barres = snap["underlying"]["dernieres_barres"]
    if len(barres) == 0:
        age_h = None  # donnée absente : jamais 0 !
    else:
        t_barre = datetime.fromisoformat(
            barres[-1]["heure_utc"]
        )  # DERNIÈRE barre, quel que soit le volume
        age_h = round((t_carnet - t_barre).total_seconds() / 3600, 2)

    return {
        "snapshot_id": snapshot_id,
        "session": session,
        "marche_us_ouvert": session not in SESSIONS_FERMEES,
        "age_sous_jacent_h": age_h,
        "statut_paire": snap["token"]["meta"]["pair_status"],
    }


def get_underlying_quote(snapshot_id):
    snap = charger_snapshot(snapshot_id)
    if snap is None:
        # une erreur est une DONNÉE : le modèle la lit, rien ne plante
        return {"erreur": f"snapshot inconnu : {snapshot_id}"}

    t_carnet = datetime.fromisoformat(snap["token"]["depth_call_at_utc"])

    barres = snap["underlying"]["dernieres_barres"]

    # 1. Absence d'abord : on ne touche à [-1] qu'une fois qu'on sait qu'il existe
    if len(barres) == 0:
        return {"snapshot_id": snapshot_id, "statut": "absent"}

    # 2. On garde la BARRE entière (un dict), puis on en extrait les champs
    barre = barres[-1]
    t_barre = datetime.fromisoformat(barre["heure_utc"])

    # 3. Âge en MINUTES (les seuils de DONNEE_PERIMEE seront en minutes)
    age_min = round((t_carnet - t_barre).total_seconds() / 60, 2)

    return {
        "snapshot_id": snapshot_id,
        "dernier_close": round(barre["close"], 4),  # 4 décimales : moins de tokens
        "heure_derniere_barre_utc": barre["heure_utc"],  # texte, pas datetime
        "age_barre_min": age_min,
    }


from calc import prix_moyen_pour_taille, spread_bp


def get_token_book(snapshot_id, q_usd):

    # 1. Type d'abord, valeur ensuite (None <= 0 planterait avant `is None`)
    if not isinstance(q_usd, (int, float)) or q_usd <= 0:
        return {"erreur": f"q_usd invalide : {q_usd!r} (nombre > 0 attendu)"}

    snap = charger_snapshot(snapshot_id)
    if snap is None:
        # une erreur est une DONNÉE : le modèle la lit, rien ne plante
        return {"erreur": f"snapshot inconnu : {snapshot_id}"}

    # Instant du carnet, avec fuseau (même ligne que dans get_market_status)
    t_carnet = datetime.fromisoformat(snap["token"]["depth_call_at_utc"])

    # Plus récente mise à jour de TOUT le livre : `asks + bids` colle les deux listes,
    # et pour chaque niveau on lit son 3e champ (niveau[2] = secondes Unix)
    dernier_ts = max(
        niveau[2] for niveau in snap["token"]["asks"] + snap["token"]["bids"]
    )

    # Âge en secondes entières ; max(0, ...) absorbe un éventuel décalage d'horloge de 1 s
    age_maj_max_s = max(0, round(t_carnet.timestamp() - dernier_ts))

    prix_moyen_ask = prix_moyen_pour_taille(snap["token"]["asks"], q_usd)
    prix_moyen_bid = prix_moyen_pour_taille(snap["token"]["bids"], q_usd)

    absorbe = prix_moyen_ask is not None and prix_moyen_bid is not None

    spread = round(spread_bp(prix_moyen_ask, prix_moyen_bid), 2) if absorbe else None

    return {
        "snapshot_id": snapshot_id,
        "q_usd": q_usd,
        "prix_moyen_ask": (
            round(prix_moyen_ask, 4) if prix_moyen_ask is not None else None
        ),
        "prix_moyen_bid": (
            round(prix_moyen_bid, 4) if prix_moyen_bid is not None else None
        ),
        "spread_bp": (spread if spread is not None else None),
        "age_maj_max_s": age_maj_max_s,
        "absorbe": absorbe,
    }


def get_corporate_actions(snapshot_id):
    snap = charger_snapshot(snapshot_id)
    if snap is None:
        # une erreur est une DONNÉE : le modèle la lit, rien ne plante
        return {"erreur": f"snapshot inconnu : {snapshot_id}"}

    return {"snapshot_id": snapshot_id, "statut": "non_collecte", "evenements": []}


from config import FRAIS_SCENARIOS_BP


def compute_basis(snapshot_id, q_usd):

    if not isinstance(q_usd, (int, float)) or q_usd <= 0:
        return {"erreur": f"q_usd invalide : {q_usd!r} (nombre > 0 attendu)"}

    snap = charger_snapshot(snapshot_id)
    if snap is None:
        # une erreur est une DONNÉE : le modèle la lit, rien ne plante
        return {"erreur": f"snapshot inconnu : {snapshot_id}"}

    # 1. Absence d'abord : on n'indexe [-1] qu'une fois qu'on sait la liste non vide
    barres = snap["underlying"]["dernieres_barres"]
    if len(barres) == 0:
        return {"snapshot_id": snapshot_id, "statut": "absent"}  # `return` obligatoire
    prix_ref = barres[-1]["close"]

    # 2. Prix moyens ; None = Q non absorbé. `absorbe` est calculé AVANT les écarts.
    prix_ask = prix_moyen_pour_taille(snap["token"]["asks"], q_usd)
    prix_bid = prix_moyen_pour_taille(snap["token"]["bids"], q_usd)
    absorbe = prix_ask is not None and prix_bid is not None

    # 3. Tout à None par défaut : un livre non absorbé renvoie des None, jamais des zéros
    resultat = {
        "snapshot_id": snapshot_id,
        "q_usd": q_usd,
        "prix_ref": round(prix_ref, 4),
        "ecart_brut_token_cher_bp": None,
        "ecart_brut_token_bon_marche_bp": None,
        "absorbe": absorbe,
    }
    for frais in FRAIS_SCENARIOS_BP:
        resultat[f"net_token_cher_{frais}"] = None
        resultat[f"net_token_bon_marche_{frais}"] = None

    # 4. On ne calcule que si les deux côtés existent
    if absorbe:
        # brut = net avec 0 de frais (une seule formule, dans calc.py)
        resultat["ecart_brut_token_cher_bp"] = round(
            ecart_net_bp("token_cher", prix_bid, prix_ref, 0), 2
        )
        resultat["ecart_brut_token_bon_marche_bp"] = round(
            ecart_net_bp("token_bon_marche", prix_ask, prix_ref, 0), 2
        )
        for frais in FRAIS_SCENARIOS_BP:
            resultat[f"net_token_cher_{frais}"] = round(
                ecart_net_bp("token_cher", prix_bid, prix_ref, frais), 2
            )
            resultat[f"net_token_bon_marche_{frais}"] = round(
                ecart_net_bp("token_bon_marche", prix_ask, prix_ref, frais), 2
            )

    return resultat


from rag import rechercher  # B5 : recherche dans les documents des émetteurs


def search_issuer_terms(query):
    """Cherche dans les documents de l'émetteur (Kraken / Backed). Renvoie au plus 3 passages avec leur identifiant."""
    # Comme les autres outils : une entrée invalide est une DONNÉE d'erreur, pas une exception
    if not isinstance(query, str) or not query.strip():
        return {"erreur": f"query invalide : {query!r} (texte non vide attendu)"}
    passages = rechercher(query, k=3)
    # aucune correspondance : le modèle doit le dire, pas inventer
    # on ne renvoie que l'identifiant et le texte : chaque champ en plus est du token payé à chaque itération
    return {
        "query": query,
        "passages": [{"id": p["id"], "texte": p["texte"]} for p in passages],
    }
