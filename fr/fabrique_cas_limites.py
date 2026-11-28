# fabrique_cas_limites.py : fabrique des snapshots SYNTHÉTIQUES (cas limites) à partir de vrais snapshots.
# Pourquoi : les données réelles n'exercent que 3 des 7 étiquettes. On modifie un vrai snapshot pour que la
# bonne étiquette soit CONNUE PAR CONSTRUCTION. Sorties : data/snapshots_synth.jsonl et data/etiquettes_synth.csv.
# Ne touche JAMAIS à data/snapshots.jsonl. Relance possible : les deux fichiers de sortie sont réécrits à neuf.
import copy
import csv
import json
from datetime import datetime, timedelta

from config import Q_REF_USD

BASE_RUN = "20261124T143521Z"  # passe de référence : séance régulière, données fraîches, carnets absorbants

# ---------- 1) Chargement des vrais snapshots ----------
reels = {}
for ligne in open("data/snapshots.jsonl", encoding="utf-8"):
    if ligne.strip():
        s = json.loads(ligne)
        reels[s["snapshot_id"]] = s


# ---------- 2) Calcul de contrôle : prix moyen d'exécution pour Q dollars (carnet = [prix, quantité, horodatage]) ----------
def prix_moyen(niveaux, q_usd):
    reste, qte = q_usd, 0.0
    for p, q, _ in niveaux:
        p, q = float(p), float(q)
        usd = min(reste, p * q)  # dollars pris à ce niveau
        qte += usd / p  # quantité obtenue
        reste -= usd
        if reste <= 1e-9:
            return q_usd / qte  # prix moyen = dollars dépensés / quantité obtenue
    return None  # carnet épuisé : taille non absorbée


# ---------- 3) Les transformations (chacune modifie une COPIE du snapshot) ----------
def vieillir_barre(s, minutes):
    """Recule l'heure de toutes les barres : la dernière barre devient vieille -> DONNEE_PERIMEE."""
    u = s["underlying"]
    for b in u["dernieres_barres"]:
        b["heure_utc"] = (
            datetime.fromisoformat(b["heure_utc"]) - timedelta(minutes=minutes)
        ).isoformat()
    u["derniere_barre_avec_volume_utc"] = (
        datetime.fromisoformat(u["derniere_barre_avec_volume_utc"])
        - timedelta(minutes=minutes)
    ).isoformat()


def vieillir_carnet(s, secondes):
    """Recule l'horodatage de tous les niveaux du carnet : carnet périmé -> DONNEE_PERIMEE."""
    for cote in ("asks", "bids"):
        for niveau in s["token"][cote]:
            niveau[2] -= secondes


def assecher_carnet(s, usd_total):
    """Réduit les quantités pour que chaque côté vaille moins que Q dollars -> LIQUIDITE."""
    for cote in ("asks", "bids"):
        niveaux = s["token"][cote]
        total = sum(float(p) * float(q) for p, q, _ in niveaux)
        facteur = usd_total / total
        for niveau in niveaux:
            niveau[1] = f"{float(niveau[1]) * facteur:.8f}"


def creer_ecart(s, cible_bp):
    """Déplace le prix du sous-jacent pour que l'écart brut 'token cher' vaille cible_bp.
    Ecart = (prix moyen du bid / référence - 1) * 10 000, donc référence = prix moyen du bid / (1 + cible / 10 000).
    """
    bid = prix_moyen(s["token"]["bids"], Q_REF_USD)
    ref = s["underlying"]["dernieres_barres"][-1]["close"]
    facteur = (bid / (1 + cible_bp / 10_000)) / ref
    for b in s["underlying"]["dernieres_barres"]:
        b["close"] = (
            b["close"] * facteur
        )  # toutes les barres : le prix reste cohérent d'une barre à l'autre


# ---------- 4) Les cas : (étiquette attendue, description, ticker de base, fonction, argument) ----------
CAS = [
    (
        "DONNEE_PERIMEE",
        "barre sous-jacent vieillie de 10 min",
        "AAPL",
        vieillir_barre,
        10,
    ),
    ("DONNEE_PERIMEE", "carnet vieilli de 300 s", "TSLA", vieillir_carnet, 300),
    (
        "LIQUIDITE",
        "carnet asséché (0,4 x Q de chaque côté)",
        "SPY",
        assecher_carnet,
        0.4 * Q_REF_USD,
    ),
    (
        "LIQUIDITE",
        "carnet asséché (0,4 x Q de chaque côté)",
        "AAPL",
        assecher_carnet,
        0.4 * Q_REF_USD,
    ),
    (
        "FRAIS",
        "écart brut token cher forcé à +30 bp (net 10 bp = 20)",
        "AAPL",
        creer_ecart,
        30,
    ),
    (
        "FRAIS",
        "écart brut token cher forcé à +30 bp (net 10 bp = 20)",
        "SPY",
        creer_ecart,
        30,
    ),
    (
        "FRAIS",
        "écart brut token cher forcé à +30 bp (net 10 bp = 20)",
        "MSFT",
        creer_ecart,
        30,
    ),
    (
        "CANDIDAT",
        "écart brut token cher forcé à +50 bp (net 10 bp = 40)",
        "TSLA",
        creer_ecart,
        50,
    ),
    (
        "CANDIDAT",
        "écart brut token cher forcé à +50 bp (net 10 bp = 40)",
        "SPY",
        creer_ecart,
        50,
    ),
    (
        "CANDIDAT",
        "écart brut token cher forcé à +50 bp (net 10 bp = 40)",
        "NVDA",
        creer_ecart,
        50,
    ),
]

# ---------- 5) Fabrication ----------
lignes_csv = []
with open("data/snapshots_synth.jsonl", "w", encoding="utf-8") as f:
    for k, (etiquette, description, ticker, fonction, argument) in enumerate(
        CAS, start=1
    ):
        base_id = f"{BASE_RUN}_{ticker}"
        s = copy.deepcopy(
            reels[base_id]
        )  # copie profonde : le vrai snapshot reste intact
        fonction(s, argument)
        sid = f"SYNTH-{k:02d}_{ticker}"  # identifiant NEUTRE : il ne doit pas révéler l'étiquette
        s["snapshot_id"] = sid
        s["synthetique"] = {"base": base_id, "transformation": description}
        f.write(json.dumps(s, ensure_ascii=False) + "\n")
        lignes_csv.append(
            {
                "snapshot_id": sid,
                "etiquette": etiquette,
                "note": f"synthétique : {description} (base {base_id})",
            }
        )

with open("data/etiquettes_synth.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["snapshot_id", "etiquette", "note"])
    w.writeheader()
    w.writerows(lignes_csv)

for l in lignes_csv:
    print(l["snapshot_id"], l["etiquette"], "|", l["note"])
print(len(lignes_csv), "snapshots synthétiques écrits")
