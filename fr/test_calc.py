# test_calc.py : vérifie calc.py. Lancer depuis le dossier basiswatch :  python test_calc.py
# Chaque test = un assert : valeur calculée comparée à une valeur attendue CALCULÉE À LA MAIN.
# Si un assert est faux, Python s'arrête et affiche le message. Pas de print : un print ne vérifie rien (A4, A5).
from calc import prix_moyen_pour_taille, ecart_brut_bp, ecart_net_bp

# ---------------------------------------------------------------------------
# Carnets inventés, vérifiables à la main. Niveau = [prix, volume, timestamp] ; le timestamp ne sert pas ici.
# Valeur de chaque niveau d'asks : 5 × 100,00 = 500 ; 10 × 100,10 = 1001 ; 20 × 100,30 = 2006. Total = 3507 $.
asks = [["100.00", "5", 0], ["100.10", "10", 0], ["100.30", "20", 0]]
# Bids (du plus haut au plus bas) : 5 × 100,40 = 502 ; 10 × 100,30 = 1003 ; 20 × 100,00 = 2000.
bids = [["100.40", "5", 0], ["100.30", "10", 0], ["100.00", "20", 0]]

# ---------------------------------------------------------------------------
# prix_moyen_pour_taille : on ne compare JAMAIS deux flottants avec ==, d'où abs(a - b) < tolérance.

# Cas 1 : 500 $ tiennent exactement dans le 1er niveau → prix moyen = prix du niveau.
x = prix_moyen_pour_taille(asks, 500)
assert abs(x - 100.00) < 0.0001, f"cas 1 : attendu 100.00, obtenu {x}"

# Cas 2 : 1200,70 $ = 500 $ au niveau 1 (5 unités) + 700,70 $ au niveau 2 (7 unités) → 1200,70 / 12.
x = prix_moyen_pour_taille(asks, 1200.70)
assert abs(x - 100.058333) < 0.0001, f"cas 2 : attendu 100.0583, obtenu {x}"

# Cas 3 : 3005,50 $ traversent les 3 niveaux : 500 + 1001 + 1504,50 → 5 + 10 + 15 = 30 unités → 3005,50 / 30.
x = prix_moyen_pour_taille(asks, 3005.50)
assert abs(x - 100.183333) < 0.0001, f"cas 3 : attendu 100.1833, obtenu {x}"

# Cas 4 : 10 000 $ dépassent tout le carnet (3 507 $) → None, pas une erreur et pas zéro.
x = prix_moyen_pour_taille(asks, 10000)
assert x is None, f"cas 4 : attendu None, obtenu {x}"

# Cas 5 : le carnet est absorbé EXACTEMENT (3 507 $ = tout le carnet, 35 unités) → 3507 / 35 = 100,2.
# Teste la tolérance 1e-9 de la fonction : un « reste == 0 » exact pourrait renvoyer None à tort.
x = prix_moyen_pour_taille(asks, 3507)
assert x is not None and abs(x - 100.2) < 0.0001, f"cas 5 : attendu 100.2, obtenu {x}"

# Cas 6 : côté bids, 1000 $ = 502 $ (5 unités à 100,40) + 498 $ (498 / 100,30 = 4,9651 unités) → 1000 / 9,9651.
x = prix_moyen_pour_taille(bids, 1000)
assert abs(x - 100.3502) < 0.0001, f"cas 6 : attendu 100.3502, obtenu {x}"

# ---------------------------------------------------------------------------
# ecart_brut_bp : 1 bp = 0,01 % ; (prix_token / prix_ref - 1) × 10 000.

# (349,65 − 344,87) / 344,87 = 1,386 % = 138,6 bp (ton exemple du weekend).
x = ecart_brut_bp(349.65, 344.87)
assert (
    abs(x - 138.6) < 0.1
), f"ecart_brut_bp(349.65, 344.87) : attendu 138.6, obtenu {x}"

# Prix égaux : écart nul.
x = ecart_brut_bp(100, 100)
assert abs(x - 0) < 0.01, f"ecart_brut_bp(100, 100) : attendu 0, obtenu {x}"

# 101 contre 100 = 1 % = 100 bp.
x = ecart_brut_bp(101, 100)
assert abs(x - 100) < 0.01, f"ecart_brut_bp(101, 100) : attendu 100, obtenu {x}"

# Signe : token moins cher que la référence → négatif. 99 contre 100 = −1 % = −100 bp.
x = ecart_brut_bp(99, 100)
assert abs(x + 100) < 0.01, f"ecart_brut_bp(99, 100) : attendu -100, obtenu {x}"

# ---------------------------------------------------------------------------
# ecart_net_bp : brut moins frais (moins demi-spread du sous-jacent, 0 par défaut).

# Token bon marché : achat au prix moyen ask 100,0583, vente de l'action à 100,15 :
# brut = (100,15 / 100,0583 − 1) × 10 000 = +9,16 ; net avec 10 bp de frais = −0,84. L'écart a disparu.
x = ecart_net_bp("token_bon_marche", 100.0583, 100.15, 10)
assert abs(x - (-0.84)) < 0.01, f"token_bon_marche : attendu -0.84, obtenu {x}"

# Token cher : vente au prix moyen bid 100,3502, achat de l'action à 100,15 :
# brut = (100,3502 / 100,15 − 1) × 10 000 = +19,99 ; net avec 10 bp de frais = +9,99.
x = ecart_net_bp("token_cher", 100.3502, 100.15, 10)
assert abs(x - 9.99) < 0.01, f"token_cher : attendu 9.99, obtenu {x}"

# 5e argument (demi-spread du sous-jacent) : 19,99 − 10 − 5 = 4,99.
x = ecart_net_bp("token_cher", 100.3502, 100.15, 10, 5)
assert abs(x - 4.99) < 0.01, f"token_cher avec demi-spread : attendu 4.99, obtenu {x}"

# Frais à 80 bp (scénario Kraken Pro tier 1, taker) : 19,99 − 80 = −60,01. Les frais écrasent l'écart.
x = ecart_net_bp("token_cher", 100.3502, 100.15, 80)
assert abs(x - (-60.01)) < 0.01, f"token_cher à 80 bp : attendu -60.01, obtenu {x}"

# Un sens inconnu doit faire ÉCHOUER bruyamment, pas renvoyer un chiffre silencieux.
try:
    ecart_net_bp("n'importe quoi", 1, 1, 0)
    raise AssertionError("aurait dû lever ValueError")
except ValueError:
    pass  # c'est l'échec attendu

# ---------------------------------------------------------------------------
# POINT 3 : à activer quand spread_bp est corrigé dans calc.py (divisé par le milieu).
# Pour activer : décommente ce bloc ET la ligne d'import ci-dessous.
from calc import spread_bp

#
# # ask 100,05 / bid 99,95 : écart 0,10 sur un milieu de 100 = 0,1 % = 10 bp.
x = spread_bp(100.05, 99.95)
assert abs(x - 10) < 0.01, f"spread_bp(100.05, 99.95) : attendu 10, obtenu {x}"
#
# # ask 101 / bid 99 : écart 2 sur un milieu de 100 = 2 % = 200 bp.
x = spread_bp(101, 99)
assert abs(x - 200) < 0.01, f"spread_bp(101, 99) : attendu 200, obtenu {x}"
#
# # AAPL, passage 1 (1 000 $) : (349,6965 − 349,6100) / 349,6532 = 2,47 bp.
x = spread_bp(349.6965, 349.6100)
assert abs(x - 2.47) < 0.01, f"spread_bp AAPL : attendu 2.47, obtenu {x}"

from datetime import datetime
from calc import session_us


def utc(txt):
    """'2026-11-22T16:29:12' -> datetime *avec* fuseau UTC (indispensable pour astimezone)."""
    return datetime.fromisoformat(txt + "+00:00")


assert session_us(utc("2026-11-22T16:29:12")) == "weekend"
assert session_us(utc("2026-11-23T14:30:00")) == "reguliere"
assert session_us(utc("2026-11-23T10:00:00")) == "pre_marche"
assert session_us(utc("2026-11-23T14:29:59")) == "pre_marche"
assert session_us(utc("2026-11-23T14:30:00")) == "reguliere"
assert session_us(utc("2026-11-23T21:00:00")) == "apres_bourse"
assert session_us(utc("2026-11-24T02:00:00")) == "nuit"
assert session_us(utc("2026-11-26T15:00:00")) == "ferie"
assert session_us(utc("2026-11-21T00:59:00")) == "apres_bourse"
assert session_us(utc("2026-11-21T01:00:00")) == "weekend"

print("tous les tests passent")
