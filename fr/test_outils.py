from outils import get_market_status

r = get_market_status("20261122T162912Z_AAPL")
assert r["session"] == "weekend" and r["marche_us_ouvert"] is False
assert r["age_sous_jacent_h"] == 39.59 and r["statut_paire"] == "online"

assert get_market_status("20261122T162912Z_MSFT")["statut_paire"] == "post_only"
assert (
    get_market_status("20261122T164041Z_AAPL")["age_sous_jacent_h"] is None
)  # aucune barre
r = get_market_status("20261123T111348Z_AAPL")
assert r["session"] == "pre_marche" and r["marche_us_ouvert"] is True
r = get_market_status("20261123T193513Z_AAPL")
assert r["session"] == "reguliere" and r["age_sous_jacent_h"] == 0.01
assert "erreur" in get_market_status("n_existe_pas")
print("get_market_status : OK")

############################################################

from outils import get_underlying_quote

r = get_underlying_quote(
    "20261122T162912Z_AAPL"
)  # week-end : barre figée depuis vendredi
assert r["dernier_close"] == 344.87
assert r["heure_derniere_barre_utc"] == "2026-11-21T00:59:00+00:00"
assert r["age_barre_min"] == 2375.16  # 39 h 35 min 9 s

r = get_underlying_quote("20261123T193513Z_AAPL")  # marché ouvert
assert r["dernier_close"] == 350.11 and r["age_barre_min"] == 0.73

assert get_underlying_quote("20261122T164041Z_AAPL")["statut"] == "absent"
assert "erreur" in get_underlying_quote("n_existe_pas")
print("get_underlying_quote : OK")

############################################################

from outils import get_token_book

r = get_token_book("20261122T162912Z_AAPL", 1000)
assert r["absorbe"] is True
assert (
    2.0 < r["spread_bp"] < 3.0
)  # calculé à la main : ≈ 2,4 bp (ask ≈ 349,695, bid ≈ 349,61)
assert (
    r["prix_moyen_ask"] > r["prix_moyen_bid"]
)  # un ask moyen est toujours au-dessus du bid moyen

r = get_token_book(
    "20261122T162912Z_AAPL", 10000000
)  # 10 M$ : le livre n'a pas cette profondeur
assert r["absorbe"] is False and r["prix_moyen_ask"] is None and r["spread_bp"] is None

assert "erreur" in get_token_book("20261122T162912Z_AAPL", 0)
assert "erreur" in get_token_book("20261122T162912Z_AAPL", None)
assert "erreur" in get_token_book("n_existe_pas", 1000)

r = get_token_book("20261122T162912Z_AAPL", 1000)
assert 0 <= r["age_maj_max_s"] < 60
print("get_token_book : OK")

############################################################

from outils import get_corporate_actions

r = get_corporate_actions("20261122T162912Z_AAPL")
assert (
    r["statut"] == "non_collecte" and r["evenements"] == []
)  # donnée absente ≠ "aucun événement"
assert "erreur" in get_corporate_actions("n_existe_pas")  # snapshot inconnu -> erreur
print("get_corporate_actions : OK")

############################################################

from outils import compute_basis

r = compute_basis("20261122T162912Z_AAPL", 1000)
assert r["absorbe"] is True
assert abs(r["ecart_brut_token_cher_bp"] - 137.44) < 0.05
assert abs(r["ecart_brut_token_bon_marche_bp"] - (-138.02)) < 0.05
assert abs(r["net_token_cher_10"] - 127.44) < 0.05
assert abs(r["net_token_cher_80"] - 57.44) < 0.05
assert abs(r["net_token_bon_marche_10"] - (-148.02)) < 0.05
assert abs(r["net_token_bon_marche_80"] - (-218.02)) < 0.05

assert (
    compute_basis("20261122T164041Z_AAPL", 1000)["statut"] == "absent"
)  # aucune barre
r = compute_basis("20261122T162912Z_AAPL", 10_000_000)  # Q non absorbé
assert r["absorbe"] is False and r["net_token_cher_10"] is None
assert "erreur" in compute_basis("n_existe_pas", 1000)
print("compute_basis : OK")


#####################

for q in (1000, 10_000, 10_000_000):
    a = get_token_book("20261122T162912Z_AAPL", q)["absorbe"]
    b = compute_basis("20261122T162912Z_AAPL", q)["absorbe"]
    assert a == b, f"incohérence à q={q} : {a} / {b}"
print("cohérence absorbe : OK")
